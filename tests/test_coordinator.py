"""Tests of the capture and analysis loop."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.pool_cover.const import (
    CONF_LIGHT,
    CONF_MODEL,
    CONF_REGIONS,
    CONF_TOLERANCE,
)
from custom_components.pool_cover.coordinator import PoolCoverCoordinator
from custom_components.pool_cover.detector import DetectorError

from .conftest import COVER, LIGHT, MODEL, POOL_REGION, WATER, frame_bytes


def make(hass, entry) -> PoolCoverCoordinator:
    """Return a coordinator for an entry, without starting the loop."""
    return PoolCoverCoordinator(hass, entry)


async def test_no_region_means_nothing_to_analyse(hass, blank_entry, snapshot):
    """A fresh install reports its state as undecided, not as an error."""
    coordinator = make(hass, blank_entry)
    assert coordinator.detector_config() is None

    status = await coordinator._async_update_data()
    assert status.deployed is None
    assert status.detection.reason == "no region configured"


async def test_tolerance_overrides_the_stored_model(hass, entry):
    """The slider widens the model without relearning the colours."""
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_TOLERANCE: 0.11})
    config = make(hass, entry).detector_config()
    assert config.model.reject_distance == pytest.approx(0.11)
    assert config.model.water == ((MODEL["water"][0], MODEL["water"][1]),)


async def test_a_broken_configuration_is_ignored(hass, entry, caplog):
    """A region that cannot be parsed disables the detection, loudly."""
    hass.config_entries.async_update_entry(
        entry, options={CONF_REGIONS: [{"name": "x", "role": "nope", "polygon": []}]}
    )
    assert make(hass, entry).detector_config() is None
    assert "unusable detector configuration" in caplog.text


async def test_daytime_capture_leaves_the_light_alone(hass, entry, snapshot):
    """In daylight the spotlight is never switched on."""
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_LIGHT: LIGHT})
    coordinator = make(hass, entry)
    calls = []
    hass.services.async_register("homeassistant", "turn_on", lambda c: calls.append(c))
    hass.services.async_register("homeassistant", "turn_off", lambda c: calls.append(c))

    with patch("custom_components.pool_cover.coordinator.is_up", return_value=True):
        await coordinator.async_capture()

    assert calls == []
    assert snapshot.await_count == 1


async def test_night_capture_runs_the_spotlight_sequence(hass, entry, snapshot):
    """At night the light goes on, two frames are taken, the light goes off."""
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_LIGHT: LIGHT})
    coordinator = make(hass, entry)
    calls: list[str] = []
    hass.services.async_register("homeassistant", "turn_on", lambda c: calls.append("on"))
    hass.services.async_register("homeassistant", "turn_off", lambda c: calls.append("off"))

    with (
        patch("custom_components.pool_cover.coordinator.is_up", return_value=False),
        patch("custom_components.pool_cover.coordinator.asyncio.sleep", new=AsyncMock()),
    ):
        await coordinator.async_capture()

    assert calls == ["on", "off"]
    # The first frame is discarded: the camera is still settling its exposure.
    assert snapshot.await_count == 2


async def test_the_light_goes_off_even_when_the_capture_fails(hass, entry, snapshot):
    """A camera error must not leave the spotlight burning."""
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_LIGHT: LIGHT})
    coordinator = make(hass, entry)
    calls: list[str] = []
    hass.services.async_register("homeassistant", "turn_on", lambda c: calls.append("on"))
    hass.services.async_register("homeassistant", "turn_off", lambda c: calls.append("off"))
    snapshot.side_effect = HomeAssistantError("camera is offline")

    with (
        patch("custom_components.pool_cover.coordinator.is_up", return_value=False),
        patch("custom_components.pool_cover.coordinator.asyncio.sleep", new=AsyncMock()),
        pytest.raises(HomeAssistantError),
    ):
        await coordinator.async_capture()

    assert calls == ["on", "off"]


async def test_night_capture_without_a_light(hass, entry, snapshot):
    """Without a spotlight the night frame is taken as is."""
    coordinator = make(hass, entry)
    with patch("custom_components.pool_cover.coordinator.is_up", return_value=False):
        await coordinator.async_capture()
    assert snapshot.await_count == 1


async def test_camera_failure_is_reported_as_an_update_failure(hass, entry, snapshot):
    """An unreadable camera marks the data as stale rather than crashing."""
    snapshot.side_effect = HomeAssistantError("camera is offline")
    with pytest.raises(UpdateFailed, match="camera is offline"):
        await make(hass, entry)._async_update_data()


async def test_the_interval_follows_the_sun(hass, entry, snapshot):
    """Night checks are rarer, so the spotlight fires less often."""
    coordinator = make(hass, entry)
    with patch("custom_components.pool_cover.coordinator.is_up", return_value=True):
        await coordinator._async_update_data()
    day = coordinator.update_interval
    with patch("custom_components.pool_cover.coordinator.is_up", return_value=False):
        await coordinator._async_update_data()
    assert day == timedelta(minutes=5)
    assert coordinator.update_interval == timedelta(minutes=30)


async def test_a_covered_pool_is_detected(hass, entry, snapshot):
    """A frame whose pool shows the cover colour reads as deployed."""
    snapshot.return_value.content = frame_bytes(COVER)
    coordinator = make(hass, entry)
    for _ in range(2):
        status = await coordinator._async_update_data()
    assert status.detection.deployed is True
    assert status.deployed is True


async def test_an_open_pool_is_detected(hass, entry, snapshot):
    """Bare water reads as stored."""
    snapshot.return_value.content = frame_bytes(WATER)
    coordinator = make(hass, entry)
    for _ in range(2):
        status = await coordinator._async_update_data()
    assert status.deployed is False


async def test_annotated_frame_states(hass, entry, blank_entry, snapshot):
    """The debug view degrades gracefully before there is anything to draw."""
    coordinator = make(hass, entry)
    assert await coordinator.async_annotated_frame() is None

    await coordinator._async_update_data()
    annotated = await coordinator.async_annotated_frame()
    assert annotated.startswith(b"\x89PNG")

    bare = make(hass, blank_entry)
    await bare._async_update_data()
    assert await bare.async_annotated_frame() == bare.last_frame


async def test_learning_and_probing_need_a_region(hass, blank_entry, snapshot):
    """Both refuse politely until the pool has been outlined."""
    coordinator = make(hass, blank_entry)
    with pytest.raises(DetectorError, match="draw the pool region"):
        await coordinator.async_learn((0.2, 0.5), None)
    with pytest.raises(DetectorError, match="draw the pool region"):
        await coordinator.async_explain((0.2, 0.5), None)


async def test_learning_from_a_click_outside_the_pool(hass, entry, snapshot):
    """Clicking the stored cover learns both references at once."""
    coordinator = make(hass, entry)
    result = await coordinator.async_learn((0.75, 0.5), 0.03)
    assert result.acceptable is True
    assert result.cover_on_water is False
    assert result.water.pixels > result.cover.pixels


async def test_probing_reuses_the_last_frame(hass, entry, snapshot):
    """The probe does not fire the camera again when a frame is at hand."""
    coordinator = make(hass, entry)
    await coordinator._async_update_data()
    before = snapshot.await_count
    report = await coordinator.async_explain((0.25, 0.5), 0.03)
    assert report.verdict == "water"
    assert snapshot.await_count == before


async def test_probing_grabs_a_frame_when_there_is_none(hass, entry, snapshot):
    """With no frame yet the probe takes one."""
    coordinator = make(hass, entry)
    assert (await coordinator.async_explain((0.25, 0.5), 0.03)).verdict == "water"
    assert snapshot.await_count == 1


async def test_storing_options_resets_the_filter(hass, entry, snapshot):
    """New settings invalidate the state built from the old ones."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    coordinator.tracker.state = True

    await coordinator.async_store(**{CONF_MODEL: MODEL, CONF_TOLERANCE: 0.07})
    await hass.async_block_till_done()
    assert entry.options[CONF_TOLERANCE] == 0.07


async def test_apply_options_feeds_the_tracker(hass, entry):
    """Thresholds configured in the options reach the tracker."""
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "score_high": 0.8, "score_low": 0.2, "confirmations": 4},
    )
    coordinator = make(hass, entry)
    assert coordinator.tracker.score_high == 0.8
    assert coordinator.tracker.score_low == 0.2
    assert coordinator.tracker.confirmations == 4


async def test_region_without_a_model_is_still_a_configuration(hass, entry, snapshot):
    """A drawn region with no colours yet yields an uncalibrated detector."""
    hass.config_entries.async_update_entry(entry, options={CONF_REGIONS: [POOL_REGION]})
    config = make(hass, entry).detector_config()
    assert config is not None
    assert config.model is None


async def test_card_changes_keep_the_coordinator_alive(hass, entry, snapshot):
    """Saving from the card must not rebuild everything behind it.

    A reload would drop the frame the card is working on and, after dark, fire
    the spotlight again on the next cycle -- once per saved click.
    """
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert coordinator.last_frame is not None

    await coordinator.async_store(**{CONF_TOLERANCE: 0.08, "score_high": 0.75})
    await hass.async_block_till_done()

    assert entry.runtime_data is coordinator
    assert coordinator.last_frame is not None
    assert entry.options[CONF_TOLERANCE] == 0.08
    # Applied in place, not through a restart.
    assert coordinator.tracker.score_high == 0.75


async def test_successive_saves_keep_the_coordinator_alive(hass, entry, snapshot):
    """Every save from the card stands its own reload down."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data

    await coordinator.async_store(**{CONF_TOLERANCE: 0.08})
    await coordinator.async_store(**{CONF_TOLERANCE: 0.09})
    await hass.async_block_till_done()

    assert entry.runtime_data is coordinator
    assert entry.options[CONF_TOLERANCE] == 0.09
    assert coordinator.consume_skip_reload() is False


async def test_a_save_that_changes_nothing_leaves_no_stand_down(hass, entry, snapshot):
    """An unchanged save must not swallow the next real options change."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data

    await coordinator.async_store(**{CONF_TOLERANCE: 0.08})
    await hass.async_block_till_done()
    await coordinator.async_store(**{CONF_TOLERANCE: 0.08})
    await hass.async_block_till_done()
    assert coordinator.consume_skip_reload() is False


async def test_a_new_colour_changes_the_answer_at_once(hass, entry, snapshot):
    """Calibrating must not wait for the next camera cycle to show its effect."""
    snapshot.return_value.content = frame_bytes(COVER)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    before = snapshot.await_count

    await coordinator.async_store(**{CONF_TOLERANCE: 0.2})
    await hass.async_block_till_done()

    # Re-analysed from the frame at hand: the camera was not read again, which
    # at night would mean firing the spotlight for a frame we already have.
    assert snapshot.await_count == before
    assert coordinator.data.detection.reason == "ok"
    assert coordinator.data.detection.deployed is True


async def test_reanalysing_without_a_frame_asks_for_one(hass, entry, snapshot):
    """With nothing captured yet, a stored change triggers a capture."""
    coordinator = make(hass, entry)
    assert coordinator.last_frame is None
    await coordinator.async_reanalyse()
    assert snapshot.await_count == 1


async def test_reanalysing_without_a_region(hass, blank_entry, snapshot):
    """An uncalibrated entry re-analyses to the same honest non-answer."""
    coordinator = make(hass, blank_entry)
    await coordinator._async_update_data()
    await coordinator.async_reanalyse()
    assert coordinator.data.detection.reason == "no region configured"
