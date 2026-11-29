"""Tests of the integration setup and teardown."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState

from custom_components.pool_cover.const import DOMAIN


async def test_setup_and_unload(hass, entry, snapshot):
    """The entry loads, creates its entities, and unloads cleanly."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    assert hass.states.get("binary_sensor.pool_cover_deployed") is not None
    assert hass.states.get("sensor.pool_cover_score") is not None
    assert hass.states.get("number.pool_colour_tolerance") is not None
    assert hass.states.get("camera.pool_detection_view") is not None

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_card_is_served_once(hass, entry, blank_entry, snapshot):
    """Setting up the domain loads every entry, and serves the card once."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.data[f"{DOMAIN}_card_registered"] is True
    assert entry.state is ConfigEntryState.LOADED
    assert blank_entry.state is ConfigEntryState.LOADED


async def test_options_change_reloads_the_entry(hass, entry, snapshot):
    """Editing an option reloads the entry so it takes effect at once."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    hass.config_entries.async_update_entry(entry, options={**entry.options, "day_interval": 9})
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data.option("day_interval", 0) == 9


async def test_setup_survives_a_camera_that_is_not_up_yet(hass, entry):
    """A restart must not fail the entry because the camera lags behind.

    Cameras are often still starting when Home Assistant loads its config
    entries; no frame is needed to create the entities.
    """
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("binary_sensor.pool_cover_deployed") is not None
    assert entry.runtime_data.last_frame is None
    # The tolerance is a setting, so it stays usable with the camera down.
    assert hass.states.get("number.pool_colour_tolerance").state != "unavailable"


async def test_a_late_camera_is_picked_up_on_the_next_cycle(hass, entry, snapshot):
    """Once the camera answers, the next measurement goes through."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data

    hass.states.async_remove("camera.pool")
    await coordinator.async_refresh()
    assert coordinator.last_update_success is False

    hass.states.async_set("camera.pool", "idle")
    await coordinator.async_refresh()
    assert coordinator.last_update_success is True
    assert coordinator.last_frame is not None


async def test_an_unavailable_camera_is_named(hass, entry, snapshot, caplog):
    """The reason is spelled out rather than raised from deep inside."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    hass.states.async_set("camera.pool", "unavailable")
    await entry.runtime_data.async_refresh()

    assert entry.runtime_data.last_update_success is False
    assert "camera.pool is unavailable" in caplog.text
