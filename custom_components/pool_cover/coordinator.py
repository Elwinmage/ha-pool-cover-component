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
from homeassistant.const import ATTR_ENTITY_ID, SERVICE_TURN_OFF, SERVICE_TURN_ON
from homeassistant.core import HomeAssistant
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


class PoolCoverCoordinator(DataUpdateCoordinator[CoverStatus]):
    """Grab a frame on a schedule, analyse it, and filter the result."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Set up the loop for one configured camera."""
        self.entry = entry
        self.tracker = CoverStateTracker()
        self.last_frame: bytes | None = None
        self._capture_lock = asyncio.Lock()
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

        payload: dict[str, Any] = {"rois": regions}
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
        """Return one frame from the configured camera."""
        image = await camera.async_get_image(self.hass, self.camera_entity_id)
        return image.content

    async def async_capture(self) -> bytes:
        """Return a frame, lighting the camera spotlight first when it is dark.

        The first frame after the light comes on is thrown away: the camera is
        still adjusting its exposure and leaving night mode, and a reference
        colour learned from it would not match the ones measured afterwards.
        """
        light = self.option(CONF_LIGHT, None)
        async with self._capture_lock:
            if not light or not self.at_night():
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
        except HomeAssistantError as err:
            raise UpdateFailed(f"could not read {self.camera_entity_id}: {err}") from err
        self.last_frame = frame

        config = self.detector_config()
        if config is None:
            detection = Detection(0.0, None, "no region configured")
        else:
            detection = await self.hass.async_add_executor_job(analyse, frame, config)

        return CoverStatus(detection, self.tracker.update(detection), at_night)

    # --- actions used by the card ------------------------------------------

    async def async_annotated_frame(self) -> bytes | None:
        """Return the last frame with the classification drawn over it."""
        frame, config = self.last_frame, self.detector_config()
        if frame is None:
            return None
        if config is None:
            return frame
        detection = self.data.detection if self.data else None
        return await self.hass.async_add_executor_job(_render, frame, config, detection)

    async def async_learn(self, point: Point, radius: float | None) -> LearnResult:
        """Sample a reference colour from a click on a fresh frame."""
        config = self.detector_config()
        if config is None:
            raise DetectorError("draw the pool region before picking a colour")
        frame = await self.async_capture()
        self.last_frame = frame
        return await self.hass.async_add_executor_job(
            learn_from_click, frame, point, config, radius or DEFAULT_SAMPLE_RADIUS
        )

    async def async_explain(self, point: Point, radius: float | None) -> PixelReport:
        """Report how the detector reads one spot of the last frame."""
        config = self.detector_config()
        if config is None:
            raise DetectorError("draw the pool region first")
        frame = self.last_frame or await self.async_capture()
        self.last_frame = frame
        return await self.hass.async_add_executor_job(
            explain, frame, point, config, radius or DEFAULT_SAMPLE_RADIUS
        )

    async def async_store(self, **options: Any) -> None:
        """Persist options coming from the card and run a fresh cycle."""
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, **options}
        )
        self.tracker.reset()
        await self.async_request_refresh()


def _render(frame: bytes, config: DetectorConfig, detection: Detection | None) -> bytes:
    """Return the annotated frame encoded as PNG."""
    buffer = io.BytesIO()
    annotate(frame, config, detection).save(buffer, format="PNG")
    return buffer.getvalue()
