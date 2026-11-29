"""WebSocket commands backing the Lovelace card.

The card needs answers, not just acknowledgements -- the centroid that was
learned, the separation it achieved, whether the result holds on the frame it
came from -- which is why these are commands rather than services.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_MODEL,
    CONF_REGIONS,
    CONF_TOLERANCE,
    DOMAIN,
    MAX_REJECT_DISTANCE,
    MIN_REJECT_DISTANCE,
)
from .detector import DetectorError, Roi

_REGISTERED = f"{DOMAIN}_ws_registered"

POINT = vol.All(
    vol.ExactSequence([vol.Coerce(float), vol.Coerce(float)]),
    vol.Coerce(tuple),
)


@callback
def async_register_websocket_api(hass: HomeAssistant) -> None:
    """Register the card commands, once per Home Assistant instance."""
    if hass.data.get(_REGISTERED):
        return
    hass.data[_REGISTERED] = True
    websocket_api.async_register_command(hass, ws_entries)
    websocket_api.async_register_command(hass, ws_describe)
    websocket_api.async_register_command(hass, ws_set_regions)
    websocket_api.async_register_command(hass, ws_set_tolerance)
    websocket_api.async_register_command(hass, ws_learn)
    websocket_api.async_register_command(hass, ws_explain)


def _coordinator(hass: HomeAssistant, entry_id: str):
    """Return the coordinator of a loaded entry, or raise a websocket error.

    ``runtime_data`` only exists once the entry has been set up, so its
    presence is the whole check: an entry that carries it always carries a
    coordinator.
    """
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or not hasattr(entry, "runtime_data"):
        raise websocket_api.ActiveConnectionError(f"unknown or unloaded entry {entry_id}")
    return entry.runtime_data


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/entries"})
@callback
def ws_entries(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List the configured cameras, so the card editor can offer them."""
    connection.send_result(
        msg["id"],
        [
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "camera_entity_id": entry.data.get("camera_entity_id"),
            }
            for entry in hass.config_entries.async_entries(DOMAIN)
        ],
    )


def _debug_camera(hass: HomeAssistant, entry_id: str) -> str | None:
    """Return the entity id of the annotated view of an entry."""
    registry = er.async_get(hass)
    return registry.async_get_entity_id("camera", DOMAIN, f"{entry_id}_debug")


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/describe",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_describe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return everything the card needs to draw itself."""
    coordinator = _coordinator(hass, msg["entry_id"])
    status = coordinator.data
    connection.send_result(
        msg["id"],
        {
            "camera_entity_id": coordinator.camera_entity_id,
            "debug_entity_id": _debug_camera(hass, msg["entry_id"]),
            "regions": coordinator.option(CONF_REGIONS, []),
            "model": coordinator.option(CONF_MODEL, None),
            "tolerance": coordinator.tolerance,
            "tolerance_range": [MIN_REJECT_DISTANCE, MAX_REJECT_DISTANCE],
            "detection": None if status is None else status.detection.as_dict(),
            "deployed": None if status is None else status.deployed,
            "at_night": None if status is None else status.at_night,
            "tracker": coordinator.tracker.as_dict(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_regions",
        vol.Required("entry_id"): str,
        vol.Required("regions"): [dict],
    }
)
@websocket_api.async_response
async def ws_set_regions(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store the regions drawn on the card."""
    coordinator = _coordinator(hass, msg["entry_id"])
    try:
        regions = [Roi.from_dict(region).as_dict() for region in msg["regions"]]
    except (DetectorError, KeyError, TypeError, ValueError) as err:
        connection.send_error(msg["id"], "invalid_region", str(err))
        return

    await coordinator.async_store(**{CONF_REGIONS: regions})
    connection.send_result(msg["id"], {"regions": regions})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_tolerance",
        vol.Required("entry_id"): str,
        vol.Required("tolerance"): vol.All(
            vol.Coerce(float), vol.Range(min=MIN_REJECT_DISTANCE, max=MAX_REJECT_DISTANCE)
        ),
    }
)
@websocket_api.async_response
async def ws_set_tolerance(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store how far a pixel may sit from a reference colour."""
    coordinator = _coordinator(hass, msg["entry_id"])
    await coordinator.async_store(**{CONF_TOLERANCE: msg["tolerance"]})
    connection.send_result(msg["id"], {"tolerance": msg["tolerance"]})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/learn",
        vol.Required("entry_id"): str,
        vol.Required("point"): POINT,
        vol.Optional("radius"): vol.Coerce(float),
        vol.Optional("apply", default=True): bool,
    }
)
@websocket_api.async_response
async def ws_learn(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Sample a reference colour where the user clicked."""
    coordinator = _coordinator(hass, msg["entry_id"])
    try:
        result = await coordinator.async_learn(msg["point"], msg.get("radius"))
    except DetectorError as err:
        connection.send_error(msg["id"], "not_ready", str(err))
        return

    stored = False
    if msg["apply"] and result.acceptable and result.model is not None:
        model = result.model.as_dict()
        await coordinator.async_store(
            **{CONF_MODEL: model, CONF_TOLERANCE: model["reject_distance"]}
        )
        stored = True
    connection.send_result(msg["id"], {**result.as_dict(), "stored": stored})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/explain",
        vol.Required("entry_id"): str,
        vol.Required("point"): POINT,
        vol.Optional("radius"): vol.Coerce(float),
    }
)
@websocket_api.async_response
async def ws_explain(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Report how the detector reads one spot."""
    coordinator = _coordinator(hass, msg["entry_id"])
    try:
        report = await coordinator.async_explain(msg["point"], msg.get("radius"))
    except DetectorError as err:
        connection.send_error(msg["id"], "not_ready", str(err))
        return
    connection.send_result(msg["id"], report.as_dict())
