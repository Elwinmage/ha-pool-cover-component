"""Capture and analysis loop behind the pool cover entities."""

from __future__ import annotations

import asyncio
import io
import logging
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from homeassistant.components import camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.sun import is_up
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_CAMERA,
    CONF_CONFIRMATIONS,
    CONF_DAY_INTERVAL,
    CONF_LIGHT,
    CONF_LIGHT_DELAY,
    CONF_MODEL,
    CONF_NIGHT_INTERVAL,
    CONF_REGIONS,
    CONF_SCORE_HIGH,
    CONF_SCORE_LOW,
    CONF_TOLERANCE,
    DEFAULT_CONFIRMATIONS,
    DEFAULT_COVER_TYPE,
    DEFAULT_DAY_INTERVAL,
    DEFAULT_LIGHT_DELAY,
    DEFAULT_NIGHT_INTERVAL,
    DEFAULT_REJECT_DISTANCE,
    DEFAULT_SAMPLE_RADIUS,
    DEFAULT_SCORE_HIGH,
    DEFAULT_SCORE_LOW,
    DOMAIN,
)
from .detector import (
    Detection,
    DetectorConfig,
    DetectorError,
    LearnResult,
    PixelReport,
    analyse,
    annotate,
    explain,
    learn_from_click,
)
from .tracker import CoverStateTracker

_LOGGER = logging.getLogger(__name__)

Point = tuple[float, float]


@dataclass(frozen=True)
class CoverStatus:
    """What the coordinator publishes to the entities after each cycle."""

    detection: Detection
    deployed: bool | None
    at_night: bool
    cover_type: str | None = None


class PoolCoverCoordinator(DataUpdateCoordinator[CoverStatus]):
    """Grab a frame on a schedule, analyse it, and filter the result."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Set up the loop for one configured camera."""
        self.entry = entry
        self.tracker = CoverStateTracker()
        self.last_frame: bytes | None = None
        self._capture_lock = asyncio.Lock()
        self._skip_reloads = 0
        super().__init__(
            hass,
            _LOGGER,
            name=entry.title or DOMAIN,
            update_interval=timedelta(minutes=DEFAULT_DAY_INTERVAL),
        )
        self.apply_options()

    # --- configuration ------------------------------------------------------

    @property
    def camera_entity_id(self) -> str:
        """Return the camera this entry watches."""
        return self.entry.data[CONF_CAMERA]

    def option(self, key: str, default: Any) -> Any:
        """Return one option, falling back to its default."""
        value = self.entry.options.get(key)
        return default if value is None else value

    def apply_options(self) -> None:
        """Push the stored thresholds into the tracker."""
        self.tracker.score_high = float(self.option(CONF_SCORE_HIGH, DEFAULT_SCORE_HIGH))
        self.tracker.score_low = float(self.option(CONF_SCORE_LOW, DEFAULT_SCORE_LOW))
        self.tracker.confirmations = int(self.option(CONF_CONFIRMATIONS, DEFAULT_CONFIRMATIONS))

    @property
    def tolerance(self) -> float:
        """Return the accepted distance to a reference colour."""
        return float(self.option(CONF_TOLERANCE, DEFAULT_REJECT_DISTANCE))

    def detector_config(self) -> DetectorConfig | None:
        """Build the detector configuration from the stored options.

        Returns ``None`` while no region has been drawn yet: there is nothing
        to analyse, and that is a normal state for a fresh install rather than
        an error.
        """
        regions = self.option(CONF_REGIONS, [])
        if not regions:
            return None

        payload: dict[str, Any] = {"rois": regions, "tolerance_hint": self.tolerance}
        model = self.option(CONF_MODEL, None)
        if model:
            # The tolerance is owned by the options, not by the stored model,
            # so that the card can widen it without relearning the colours.
            payload["model"] = {**model, "reject_distance": self.tolerance}
        try:
            return DetectorConfig.from_dict(payload)
        except (DetectorError, KeyError, TypeError, ValueError) as err:
            _LOGGER.warning("Ignoring an unusable detector configuration: %s", err)
            return None

    # --- capture ------------------------------------------------------------

    def at_night(self) -> bool:
        """Return whether the sun is currently below the horizon."""
        return not is_up(self.hass)

    async def _snapshot(self) -> bytes:
        """Return one frame from the configured camera.

        The camera is checked first: asking a missing or unavailable entity
        for a picture raises deep inside the camera component, which is noisy
        for something as ordinary as a camera that has not started yet.
        """
        state = self.hass.states.get(self.camera_entity_id)
        if state is None:
            raise HomeAssistantError(f"{self.camera_entity_id} does not exist yet")
        if state.state == STATE_UNAVAILABLE:
            raise HomeAssistantError(f"{self.camera_entity_id} is unavailable")

        image = await camera.async_get_image(self.hass, self.camera_entity_id)
        return image.content

    async def async_first_refresh(self, _hass: HomeAssistant) -> None:
        """Take the first measurement, once Home Assistant has started."""
        await self.async_refresh()

    @property
    def light_entity_id(self) -> str | None:
        """Return the spotlight to use for night frames, if any."""
        return self.option(CONF_LIGHT, None)

    async def async_capture(self, force_light: bool = False) -> bytes:
        """Return a frame, lighting the camera spotlight first when it is dark.

        The first frame after the light comes on is thrown away: the camera is
        still adjusting its exposure and leaving night mode, and a reference
        colour learned from it would not match the ones measured afterwards.

        ``force_light`` runs the same sequence in broad daylight, which is what
        the card asks for when the user wants to see the pool lit right now.
        """
        light = self.light_entity_id
        async with self._capture_lock:
            if not light or not (force_light or self.at_night()):
                return await self._snapshot()

            await self.hass.services.async_call(
                "homeassistant",
                SERVICE_TURN_ON,
                {ATTR_ENTITY_ID: light},
                blocking=True,
            )
            try:
                await asyncio.sleep(float(self.option(CONF_LIGHT_DELAY, DEFAULT_LIGHT_DELAY)))
                await self._snapshot()
                return await self._snapshot()
            finally:
                await self.hass.services.async_call(
                    "homeassistant",
                    SERVICE_TURN_OFF,
                    {ATTR_ENTITY_ID: light},
                    blocking=True,
                )

    async def _async_update_data(self) -> CoverStatus:
        """Run one capture and analysis cycle."""
        at_night = self.at_night()
        minutes = self.option(
            CONF_NIGHT_INTERVAL if at_night else CONF_DAY_INTERVAL,
            DEFAULT_NIGHT_INTERVAL if at_night else DEFAULT_DAY_INTERVAL,
        )
        self.update_interval = timedelta(minutes=int(minutes))

        try:
            frame = await self.async_capture()
        except (HomeAssistantError, TimeoutError) as err:
            raise UpdateFailed(f"could not read {self.camera_entity_id}: {err}") from err
        self.last_frame = frame

        config = self.detector_config()
        if config is None:
            detection = Detection(0.0, None, "no region configured")
        else:
            detection = await self.hass.async_add_executor_job(analyse, frame, config)

        deployed = self.tracker.update(detection)
        return CoverStatus(detection, deployed, at_night, self.tracker.cover_type)

    # --- actions used by the card ------------------------------------------

    async def async_refresh_frame(self, force_light: bool = False) -> bytes:
        """Take a fresh frame for the card and keep it as the current one."""
        frame = await self.async_capture(force_light=force_light)
        self.last_frame = frame
        self.async_update_listeners()
        return frame

    async def async_annotated_frame(self) -> bytes | None:
        """Return the last frame with the classification drawn over it."""
        frame, config = self.last_frame, self.detector_config()
        if frame is None:
            return None
        if config is None:
            return frame
        detection = self.data.detection if self.data else None
        return await self.hass.async_add_executor_job(_render, frame, config, detection)

    async def async_learn(
        self, point: Point, radius: float | None, cover_type: str = DEFAULT_COVER_TYPE
    ) -> LearnResult:
        """Sample a reference colour from a click on a fresh frame."""
        config = self.detector_config()
        if config is None:
            raise DetectorError("draw the pool region before picking a colour")
        frame = await self.async_refresh_frame()
        return await self.hass.async_add_executor_job(
            learn_from_click,
            frame,
            point,
            config,
            radius or DEFAULT_SAMPLE_RADIUS,
            cover_type,
        )

    async def async_explain(self, point: Point, radius: float | None) -> PixelReport:
        """Report how the detector reads one spot of the last frame."""
        config = self.detector_config()
        if config is None:
            raise DetectorError("draw the pool region first")
        frame = self.last_frame or await self.async_refresh_frame()
        return await self.hass.async_add_executor_job(
            explain, frame, point, config, radius or DEFAULT_SAMPLE_RADIUS
        )

    @callback
    def consume_skip_reload(self) -> bool:
        """Return whether the pending options change was applied in place."""
        if self._skip_reloads <= 0:
            return False
        self._skip_reloads -= 1
        return True

    async def async_store(self, **options: Any) -> None:
        """Persist options coming from the card and apply them in place.

        Reloading the entry would rebuild the coordinator, which throws away
        the frame the card is working on and, after dark, fires the spotlight
        again on the next cycle -- once per saved click. So the change is
        applied here and the reload listener is told to stand down.

        The stand-down is counted before the update, because Home Assistant
        starts the listener eagerly, inside ``async_update_entry``. A save
        that changes nothing fires no listener, so its stand-down is taken
        back: left pending, it would swallow the next genuine options change
        made from the options flow.
        """
        self._skip_reloads += 1
        if not self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, **options}
        ):
            self._skip_reloads -= 1
        self.apply_options()
        self.tracker.reset()
        await self.async_reanalyse()

    async def async_reanalyse(self) -> None:
        """Re-run the analysis on the frame at hand.

        Called after the card changes a region, a colour or the tolerance: the
        answer must change at once, and re-reading the camera would fire the
        spotlight again for a frame we already have.
        """
        frame = self.last_frame
        if frame is None:
            # Nothing to re-analyse yet, so run a full cycle now. A debounced
            # request would answer in ten seconds and leave a timer behind.
            await self.async_refresh()
            return

        config = self.detector_config()
        if config is None:
            detection = Detection(0.0, None, "no region configured")
        else:
            detection = await self.hass.async_add_executor_job(analyse, frame, config)
        deployed = self.tracker.update(detection)
        self.async_set_updated_data(
            CoverStatus(detection, deployed, self.at_night(), self.tracker.cover_type)
        )


def _render(frame: bytes, config: DetectorConfig, detection: Detection | None) -> bytes:
    """Return the annotated frame encoded as PNG."""
    buffer = io.BytesIO()
    annotate(frame, config, detection).save(buffer, format="PNG")
    return buffer.getvalue()
