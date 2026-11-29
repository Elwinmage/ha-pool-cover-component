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
