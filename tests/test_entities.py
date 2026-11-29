"""Tests of the entities exposed by the integration."""

from __future__ import annotations

from custom_components.pool_cover.binary_sensor import PoolCoverBinarySensor
from custom_components.pool_cover.camera import PoolCoverDebugCamera
from custom_components.pool_cover.const import CONF_TOLERANCE
from custom_components.pool_cover.coordinator import PoolCoverCoordinator
from custom_components.pool_cover.sensor import PoolCoverScoreSensor

from .conftest import COVER, frame_bytes

BINARY = "binary_sensor.pool_cover_deployed"
SCORE = "sensor.pool_cover_score"
REASON = "sensor.pool_detection_reason"
TOLERANCE = "number.pool_colour_tolerance"
DEBUG = "camera.pool_detection_view"


async def test_states_after_a_covered_frame(hass, entry, snapshot):
    """A covered pool lights up the binary sensor and its attributes."""
    snapshot.return_value.content = frame_bytes(COVER)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    # One extra cycle: the tracker asks for two agreeing measurements.
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()

    state = hass.states.get(BINARY)
    assert state.state == "on"
    assert state.attributes["score"] > 0.9
    assert state.attributes["reason"] == "ok"
    assert state.attributes["regions"][0]["name"] == "pool"

    assert float(hass.states.get(SCORE).state) > 90
    assert hass.states.get(REASON).state == "ok"
    assert float(hass.states.get(TOLERANCE).state) == 0.06


async def test_entities_before_the_first_cycle(hass, entry):
    """Nothing has been measured yet, and the entities say so."""
    coordinator = PoolCoverCoordinator(hass, entry)
    assert PoolCoverBinarySensor(coordinator).is_on is None
    assert PoolCoverBinarySensor(coordinator).extra_state_attributes == {}
    assert PoolCoverScoreSensor(coordinator).native_value is None
    assert await PoolCoverDebugCamera(coordinator).async_camera_image() is None


async def test_tolerance_is_settable_from_the_dashboard(hass, entry, snapshot):
    """Moving the slider stores the value and re-runs the detection."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": TOLERANCE, "value": 0.12},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert entry.options[CONF_TOLERANCE] == 0.12


async def test_debug_camera_serves_the_annotated_frame(hass, entry, snapshot):
    """The debug view returns a PNG once a frame has been analysed."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    camera = PoolCoverDebugCamera(entry.runtime_data)
    assert (await camera.async_camera_image()).startswith(b"\x89PNG")
    assert hass.states.get(DEBUG) is not None


async def test_frame_camera_serves_the_analysed_frame(hass, entry, snapshot):
    """The plain view hands back exactly the frame the detector worked on."""
    from custom_components.pool_cover.camera import PoolCoverFrameCamera

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coordinator = entry.runtime_data
    camera = PoolCoverFrameCamera(coordinator)
    assert await camera.async_camera_image() == coordinator.last_frame
    assert hass.states.get("camera.pool_analysed_frame") is not None
