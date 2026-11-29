"""Tests of the WebSocket commands used by the card."""

from __future__ import annotations

import pytest

from custom_components.pool_cover.const import CONF_MODEL, CONF_REGIONS, CONF_TOLERANCE

from .conftest import CAMERA, POOL_REGION


@pytest.fixture(name="client")
async def fixture_client(hass, entry, snapshot, hass_ws_client):
    """Return a websocket client with the entry loaded."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return await hass_ws_client(hass)


async def _ask(client, payload):
    """Send one command and return the reply."""
    await client.send_json_auto_id(payload)
    return await client.receive_json()


async def test_entries_lists_the_configured_pools(client, entry):
    """The card editor can offer every watched camera."""
    msg = await _ask(client, {"type": "pool_cover/entries"})
    assert msg["success"]
    assert msg["result"][0]["entry_id"] == entry.entry_id
    assert msg["result"][0]["camera_entity_id"] == CAMERA


async def test_describe_returns_what_the_card_draws(client, entry):
    """One call gives the card its whole state."""
    msg = await _ask(client, {"type": "pool_cover/describe", "entry_id": entry.entry_id})
    assert msg["success"]
    result = msg["result"]
    assert result["camera_entity_id"] == CAMERA
    assert result["debug_entity_id"] == "camera.pool_detection_view"
    assert result["regions"][0]["name"] == "pool"
    assert result["tolerance"] == 0.06
    assert result["tolerance_range"] == [0.005, 0.30]
    assert result["detection"]["reason"] == "ok"


async def test_unknown_entry_is_refused(client):
    """A stale card configuration gets a clear error."""
    msg = await _ask(client, {"type": "pool_cover/describe", "entry_id": "nope"})
    assert not msg["success"]


async def test_set_regions(client, entry, hass):
    """Outlining the pool stores the polygon."""
    region = {**POOL_REGION, "name": "deep end"}
    msg = await _ask(
        client,
        {"type": "pool_cover/set_regions", "entry_id": entry.entry_id, "regions": [region]},
    )
    await hass.async_block_till_done()
    assert msg["success"]
    assert entry.options[CONF_REGIONS][0]["name"] == "deep end"


async def test_set_regions_rejects_a_broken_polygon(client, entry):
    """A malformed region is refused rather than stored."""
    msg = await _ask(
        client,
        {
            "type": "pool_cover/set_regions",
            "entry_id": entry.entry_id,
            "regions": [{"name": "x", "role": "water", "polygon": [[0, 0]]}],
        },
    )
    assert not msg["success"]
    assert msg["error"]["code"] == "invalid_region"


async def test_set_tolerance(client, entry, hass):
    """The slider stores the accepted distance to a reference colour."""
    msg = await _ask(
        client,
        {"type": "pool_cover/set_tolerance", "entry_id": entry.entry_id, "tolerance": 0.1},
    )
    await hass.async_block_till_done()
    assert msg["success"]
    assert entry.options[CONF_TOLERANCE] == 0.1


async def test_set_tolerance_refuses_an_absurd_value(client, entry):
    """Outside the usable range the command is rejected by the schema."""
    msg = await _ask(
        client,
        {"type": "pool_cover/set_tolerance", "entry_id": entry.entry_id, "tolerance": 5},
    )
    assert not msg["success"]


async def test_learn_stores_an_acceptable_model(client, entry, hass):
    """A click on the stored cover teaches both references and is kept."""
    msg = await _ask(
        client,
        {
            "type": "pool_cover/learn",
            "entry_id": entry.entry_id,
            "point": [0.75, 0.5],
            "radius": 0.03,
        },
    )
    await hass.async_block_till_done()
    assert msg["success"]
    assert msg["result"]["acceptable"] is True
    assert msg["result"]["stored"] is True
    assert entry.options[CONF_MODEL]["cover"]


async def test_learn_can_be_asked_not_to_store(client, entry):
    """The card can preview a reference colour before committing to it."""
    msg = await _ask(
        client,
        {
            "type": "pool_cover/learn",
            "entry_id": entry.entry_id,
            "point": [0.75, 0.5],
            "radius": 0.03,
            "apply": False,
        },
    )
    assert msg["success"]
    assert msg["result"]["stored"] is False


async def test_learn_without_a_region(hass, blank_entry, snapshot, hass_ws_client):
    """Picking a colour before outlining the pool explains what is missing."""
    assert await hass.config_entries.async_setup(blank_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    msg = await _ask(
        client,
        {"type": "pool_cover/learn", "entry_id": blank_entry.entry_id, "point": [0.5, 0.5]},
    )
    assert not msg["success"]
    assert msg["error"]["code"] == "not_ready"


async def test_explain_reports_the_distances(client, entry):
    """The probe says how it read a spot and how close the call was."""
    msg = await _ask(
        client,
        {
            "type": "pool_cover/explain",
            "entry_id": entry.entry_id,
            "point": [0.25, 0.5],
            "radius": 0.03,
        },
    )
    assert msg["success"]
    assert msg["result"]["verdict"] == "water"
    assert msg["result"]["to_water"] < msg["result"]["to_cover"]


async def test_explain_without_a_region(hass, blank_entry, snapshot, hass_ws_client):
    """The probe needs a region too."""
    assert await hass.config_entries.async_setup(blank_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    msg = await _ask(
        client,
        {"type": "pool_cover/explain", "entry_id": blank_entry.entry_id, "point": [0.5, 0.5]},
    )
    assert not msg["success"]
    assert msg["error"]["code"] == "not_ready"
