"""Tests of the WebSocket commands used by the card."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError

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
    assert result["frame_entity_id"] == "camera.pool_analysed_frame"
    assert result["has_frame"] is True
    assert result["light_entity_id"] is None
    assert result["regions"][0]["name"] == "pool"
    assert result["tolerance"] == 0.06
    assert result["tolerance_range"] == [0.005, 0.30]
    assert result["detection"]["reason"] == "ok"


async def test_unknown_entry_is_refused(client):
    """A stale card configuration gets a clear error, not a generic one."""
    msg = await _ask(client, {"type": "pool_cover/describe", "entry_id": "nope"})
    assert not msg["success"]
    assert msg["error"]["code"] == "unknown_entry"
    assert "no longer exists" in msg["error"]["message"]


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


async def test_capture_takes_a_fresh_frame(client, entry, snapshot, hass):
    """The card can ask for a new frame at any time."""
    before = snapshot.await_count
    msg = await _ask(client, {"type": "pool_cover/capture", "entry_id": entry.entry_id})
    await hass.async_block_till_done()
    assert msg["success"]
    assert msg["result"]["lit"] is False
    assert snapshot.await_count > before
    # A manual capture is a measurement, not just a new picture.
    assert msg["result"]["detection"]["reason"] == "ok"


async def test_capture_with_the_spotlight(hass, entry, snapshot, hass_ws_client):
    """Forcing the light runs the full sequence, even in daylight."""
    from .conftest import LIGHT

    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "light_entity_id": LIGHT}
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    calls: list[str] = []
    hass.services.async_register("homeassistant", "turn_on", lambda c: calls.append("on"))
    hass.services.async_register("homeassistant", "turn_off", lambda c: calls.append("off"))
    client = await hass_ws_client(hass)

    with patch("custom_components.pool_cover.coordinator.asyncio.sleep", new=AsyncMock()):
        msg = await _ask(
            client,
            {"type": "pool_cover/capture", "entry_id": entry.entry_id, "force_light": True},
        )
        await hass.async_block_till_done()

    assert msg["success"]
    assert calls == ["on", "off"]


async def test_capture_without_a_spotlight_says_so(client, entry):
    """Asking for light when none is configured gets a usable reason."""
    msg = await _ask(
        client,
        {"type": "pool_cover/capture", "entry_id": entry.entry_id, "force_light": True},
    )
    assert not msg["success"]
    assert msg["error"]["code"] == "no_light"
    assert "spotlight" in msg["error"]["message"]


async def test_a_camera_failure_is_named(client, entry, snapshot):
    """A dead camera is reported as such, not as an unknown error."""
    snapshot.side_effect = HomeAssistantError("camera is offline")
    msg = await _ask(client, {"type": "pool_cover/capture", "entry_id": entry.entry_id})
    assert not msg["success"]
    assert msg["error"]["code"] == "capture_failed"
    assert "camera is offline" in msg["error"]["message"]


async def test_an_unexpected_failure_still_names_itself(client, entry):
    """Nothing reaches the user as "Unknown error"."""
    with patch.object(type(entry.runtime_data), "async_learn", side_effect=RuntimeError("boom")):
        msg = await _ask(
            client,
            {"type": "pool_cover/learn", "entry_id": entry.entry_id, "point": [0.5, 0.5]},
        )
    assert not msg["success"]
    assert msg["error"]["code"] == "failed"
    assert "RuntimeError: boom" in msg["error"]["message"]


async def test_an_unloaded_entry_is_named(hass, entry, blank_entry, snapshot, hass_ws_client):
    """Pointing the card at an entry that is not running says which."""
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    msg = await _ask(client, {"type": "pool_cover/describe", "entry_id": entry.entry_id})
    assert not msg["success"]
    assert msg["error"]["code"] == "not_loaded"
    assert "not loaded" in msg["error"]["message"]


@pytest.mark.parametrize(
    "payload",
    [
        {"type": "pool_cover/describe"},
        {"type": "pool_cover/capture"},
        {"type": "pool_cover/set_regions", "regions": []},
        {"type": "pool_cover/set_tolerance", "tolerance": 0.06},
        {"type": "pool_cover/learn", "point": [0.5, 0.5]},
        {"type": "pool_cover/explain", "point": [0.5, 0.5]},
        {"type": "pool_cover/forget_colours"},
    ],
)
async def test_every_command_handles_a_stale_entry(client, payload):
    """No command answers a dangling card with a generic failure."""
    msg = await _ask(client, {**payload, "entry_id": "gone"})
    assert not msg["success"]
    assert msg["error"]["code"] == "unknown_entry"


async def test_the_whole_setup_sequence_from_the_card(hass, blank_entry, snapshot, hass_ws_client):
    """Outline, pick a colour, and see the answer change straight away."""
    from .conftest import POOL_REGION

    assert await hass.config_entries.async_setup(blank_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    entry_id = blank_entry.entry_id

    # 1. Nothing is decided before the pool has been outlined.
    first = await _ask(client, {"type": "pool_cover/describe", "entry_id": entry_id})
    assert first["result"]["detection"]["reason"] == "no region configured"
    assert first["result"]["model"] is None

    # 2. Outline the water.
    drawn = await _ask(
        client,
        {
            "type": "pool_cover/set_regions",
            "entry_id": entry_id,
            "regions": [POOL_REGION],
        },
    )
    await hass.async_block_till_done()
    assert drawn["success"]

    # 3. Click the stored cover: both references are learned at once.
    learnt = await _ask(
        client,
        {
            "type": "pool_cover/learn",
            "entry_id": entry_id,
            "point": [0.75, 0.5],
            "radius": 0.03,
        },
    )
    await hass.async_block_till_done()
    assert learnt["success"]
    assert learnt["result"]["acceptable"] is True
    assert learnt["result"]["stored"] is True
    # The card has something to show the user, not just a silent success.
    assert learnt["result"]["message"]
    assert learnt["result"]["check_score"] is not None

    # 4. The next describe already reflects it, without another camera read.
    after = await _ask(client, {"type": "pool_cover/describe", "entry_id": entry_id})
    result = after["result"]
    assert result["model"] is not None
    assert result["tolerance"] == result["model"]["reject_distance"]
    assert result["detection"]["reason"] == "ok"
    assert result["detection"]["deployed"] is False


async def test_manual_captures_push_the_state_out_of_unknown(client, entry, hass, snapshot):
    """Two measurements by hand are enough to confirm a state."""
    from .conftest import COVER, frame_bytes

    snapshot.return_value.content = frame_bytes(COVER)
    entry.runtime_data.tracker.reset()

    for _ in range(2):
        msg = await _ask(client, {"type": "pool_cover/capture", "entry_id": entry.entry_id})
        await hass.async_block_till_done()
        assert msg["success"]

    assert msg["result"]["deployed"] is True


async def test_learning_leaves_the_tolerance_alone(client, entry, hass):
    """Samples are stored; the tolerance stays the user's own setting.

    Deriving it from the last click narrowed it a little every time, until
    nothing matched any more.
    """
    before = entry.runtime_data.tolerance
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

    assert msg["result"]["stored"] is True
    assert msg["result"]["suggested_tolerance"] is not None
    assert entry.runtime_data.tolerance == before


async def test_describe_counts_the_reference_colours(client, entry):
    """The card shows how much the detector has been taught."""
    msg = await _ask(client, {"type": "pool_cover/describe", "entry_id": entry.entry_id})
    assert msg["result"]["samples"] == {"water": 1, "cover": 1, "types": {"other": 1}}


async def test_forget_colours(client, entry, hass):
    """Starting over drops the references but keeps the pool outline."""
    msg = await _ask(client, {"type": "pool_cover/forget_colours", "entry_id": entry.entry_id})
    await hass.async_block_till_done()
    assert msg["success"]
    assert entry.options["model"] is None
    assert entry.options["regions"]

    after = await _ask(client, {"type": "pool_cover/describe", "entry_id": entry.entry_id})
    assert after["result"]["samples"] is None
    assert after["result"]["detection"]["reason"] == "not calibrated"


async def test_samples_accumulate_across_clicks(client, entry, hass):
    """A second click teaches another condition instead of forgetting the first."""
    for _ in range(2):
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

    assert msg["result"]["samples"] == {"water": 3, "cover": 3, "types": {"other": 3}}
