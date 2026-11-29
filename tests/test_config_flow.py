"""Tests of the config and options flow."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.pool_cover.const import (
    CONF_CAMERA,
    CONF_DAY_INTERVAL,
    CONF_LIGHT,
    CONF_MODEL,
    CONF_NIGHT_INTERVAL,
    CONF_REGIONS,
    CONF_TOLERANCE,
    DOMAIN,
)

from .conftest import CAMERA, LIGHT


async def _submit(hass, user_input):
    """Run the user step with the given input."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    with patch("custom_components.pool_cover.async_setup_entry", return_value=True):
        return await hass.config_entries.flow.async_configure(result["flow_id"], user_input)


async def test_user_flow_titles_from_the_camera_name(hass):
    """The entry is named after the camera's friendly name."""
    hass.states.async_set(CAMERA, "idle", {"friendly_name": "Pool camera"})
    result = await _submit(hass, {CONF_CAMERA: CAMERA, CONF_LIGHT: LIGHT})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Pool camera"
    assert result["data"] == {CONF_CAMERA: CAMERA}
    assert result["options"][CONF_LIGHT] == LIGHT


async def test_user_flow_falls_back_to_the_entity_id(hass):
    """Without a friendly name the entity id is made readable."""
    result = await _submit(hass, {CONF_CAMERA: "camera.by_the_pool"})
    assert result["title"] == "By The Pool"


async def test_user_flow_rejects_a_second_entry_for_one_camera(hass, entry):
    """A camera is only watched once."""
    result = await _submit(hass, {CONF_CAMERA: CAMERA})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow_keeps_the_card_settings(hass, entry, snapshot):
    """Editing the thresholds must not drop the region or the model."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_TOLERANCE: 0.09, CONF_DAY_INTERVAL: 7, CONF_NIGHT_INTERVAL: 45},
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_TOLERANCE] == 0.09
    assert entry.options[CONF_REGIONS]
    assert entry.options[CONF_MODEL]


async def test_options_flow_can_clear_the_light(hass, entry, snapshot):
    """Leaving the spotlight empty removes it instead of storing a blank."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {CONF_LIGHT: LIGHT})
    await hass.async_block_till_done()
    assert entry.options[CONF_LIGHT] == LIGHT

    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(result["flow_id"], {})
    await hass.async_block_till_done()
    assert CONF_LIGHT not in entry.options
