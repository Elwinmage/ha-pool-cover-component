"""WebSocket commands backing the Lovelace card.

The card needs answers, not just acknowledgements -- the centroid that was
learned, the separation it achieved, whether the result holds on the frame it
came from -- which is why these are commands rather than services.

Every failure is reported with a code and a sentence the card can show. An
exception escaping a handler would reach the user as "Unknown error", which
says nothing about what to do next, so nothing is left to escape.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_MODEL,
    CONF_REGIONS,
    CONF_TOLERANCE,
    COVER_TYPES,
    DEFAULT_COVER_TYPE,
    DOMAIN,
    MAX_REJECT_DISTANCE,
    MIN_REJECT_DISTANCE,
)
from .coordinator import PoolCoverCoordinator
from .detector import DetectorError, Roi

_LOGGER = logging.getLogger(__name__)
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
    for command in (
        ws_entries,
        ws_describe,
        ws_capture,
        ws_set_regions,
        ws_set_tolerance,
        ws_learn,
        ws_explain,
        ws_forget_colours,
    ):
        websocket_api.async_register_command(hass, command)


def _coordinator(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> PoolCoverCoordinator | None:
    """Return the coordinator of a loaded entry, or report why there is none.

    ``runtime_data`` only exists once the entry has been set up, so its
    presence is the whole check: an entry that carries it carries a
    coordinator.
    """
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(
            msg["id"], "unknown_entry", "This card points at a pool that no longer exists."
        )
        return None
    if not hasattr(entry, "runtime_data"):
        connection.send_error(
            msg["id"],
            "not_loaded",
            f"The {entry.title} integration is not loaded; reload it and try again.",
        )
        return None
    return entry.runtime_data


async def _guarded(
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[], Awaitable[Any]],
) -> Any:
    """Run an action, turning any failure into a message worth reading."""
    try:
        return await action()
    except DetectorError as err:
        connection.send_error(msg["id"], "not_ready", str(err))
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "capture_failed", f"Could not read the camera: {err}")
    except Exception as err:  # the user gets a reason either way
        _LOGGER.exception("pool_cover command %s failed", msg["type"])
        connection.send_error(msg["id"], "failed", f"{type(err).__name__}: {err}")
    return None


def _sample_counts(model: dict[str, Any] | None) -> dict[str, int] | None:
    """Return how many reference colours each surface holds."""
    if not model:
        return None

    def count(value: Any) -> int:
        return 1 if value and not isinstance(value[0], (list, tuple)) else len(value)

    covers = count(model["cover"])
    kinds = model.get("cover_types") or [DEFAULT_COVER_TYPE] * covers
    types: dict[str, int] = {}
    for kind in kinds:
        types[kind] = types.get(kind, 0) + 1
    return {"water": count(model["water"]), "cover": covers, "types": types}


def _debug_camera(hass: HomeAssistant, entry_id: str, key: str) -> str | None:
    """Return the entity id of one of the views of an entry."""
    registry = er.async_get(hass)
    return registry.async_get_entity_id("camera", DOMAIN, f"{entry_id}_{key}")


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
    if (coordinator := _coordinator(hass, connection, msg)) is None:
        return
    entry_id = msg["entry_id"]
    status = coordinator.data
    connection.send_result(
        msg["id"],
        {
            "camera_entity_id": coordinator.camera_entity_id,
            "frame_entity_id": _debug_camera(hass, entry_id, "frame"),
            "debug_entity_id": _debug_camera(hass, entry_id, "debug"),
            "light_entity_id": coordinator.light_entity_id,
            "has_frame": coordinator.last_frame is not None,
            "regions": coordinator.option(CONF_REGIONS, []),
            "model": coordinator.option(CONF_MODEL, None),
            "samples": _sample_counts(coordinator.option(CONF_MODEL, None)),
            "tolerance": coordinator.tolerance,
            "tolerance_range": [MIN_REJECT_DISTANCE, MAX_REJECT_DISTANCE],
            "detection": None if status is None else status.detection.as_dict(),
            "deployed": None if status is None else status.deployed,
            "cover_type": None if status is None else status.cover_type,
            "cover_types": list(COVER_TYPES),
            "at_night": coordinator.at_night(),
            "tracker": coordinator.tracker.as_dict(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/capture",
        vol.Required("entry_id"): str,
        vol.Optional("force_light", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_capture(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Take a fresh frame, optionally firing the spotlight in daylight."""
    if (coordinator := _coordinator(hass, connection, msg)) is None:
        return
    if msg["force_light"] and not coordinator.light_entity_id:
        connection.send_error(msg["id"], "no_light", "No spotlight is configured for this camera.")
        return

    async def run() -> None:
        # A fresh frame is also a fresh measurement: analysing it right away is
        # what lets the user push the state out of "unknown" by hand.
        await coordinator.async_refresh_frame(force_light=msg["force_light"])
        await coordinator.async_reanalyse()
        status = coordinator.data
        connection.send_result(
            msg["id"],
            {
                "lit": bool(coordinator.light_entity_id),
                "deployed": None if status is None else status.deployed,
                "detection": None if status is None else status.detection.as_dict(),
            },
        )

    await _guarded(connection, msg, run)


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
    if (coordinator := _coordinator(hass, connection, msg)) is None:
        return
    try:
        regions = [Roi.from_dict(region).as_dict() for region in msg["regions"]]
    except (DetectorError, KeyError, TypeError, ValueError) as err:
        connection.send_error(msg["id"], "invalid_region", str(err))
        return

    async def run() -> None:
        await coordinator.async_store(**{CONF_REGIONS: regions})
        connection.send_result(msg["id"], {"regions": regions})

    await _guarded(connection, msg, run)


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
    if (coordinator := _coordinator(hass, connection, msg)) is None:
        return

    async def run() -> None:
        await coordinator.async_store(**{CONF_TOLERANCE: msg["tolerance"]})
        connection.send_result(msg["id"], {"tolerance": msg["tolerance"]})

    await _guarded(connection, msg, run)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/learn",
        vol.Required("entry_id"): str,
        vol.Required("point"): POINT,
        vol.Optional("radius"): vol.Coerce(float),
        vol.Optional("apply", default=True): bool,
        vol.Optional("cover_type", default=DEFAULT_COVER_TYPE): vol.In(COVER_TYPES),
    }
)
@websocket_api.async_response
async def ws_learn(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Sample a reference colour where the user clicked."""
    if (coordinator := _coordinator(hass, connection, msg)) is None:
        return

    async def run() -> None:
        result = await coordinator.async_learn(msg["point"], msg.get("radius"), msg["cover_type"])
        stored = False
        if msg["apply"] and result.acceptable and result.model is not None:
            # Only the samples are stored. The tolerance stays the user's,
            # because deriving it from the last click narrows it every time.
            await coordinator.async_store(**{CONF_MODEL: result.model.as_dict()})
            stored = True
        connection.send_result(msg["id"], {**result.as_dict(), "stored": stored})

    await _guarded(connection, msg, run)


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
    if (coordinator := _coordinator(hass, connection, msg)) is None:
        return

    async def run() -> None:
        report = await coordinator.async_explain(msg["point"], msg.get("radius"))
        connection.send_result(msg["id"], report.as_dict())

    await _guarded(connection, msg, run)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/forget_colours",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.async_response
async def ws_forget_colours(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Drop every learned reference colour, keeping the pool outline."""
    if (coordinator := _coordinator(hass, connection, msg)) is None:
        return

    async def run() -> None:
        await coordinator.async_store(**{CONF_MODEL: None})
        connection.send_result(msg["id"], {"model": None})

    await _guarded(connection, msg, run)
