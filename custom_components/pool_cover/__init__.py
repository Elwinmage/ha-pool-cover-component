"""Pool cover detection from a camera snapshot."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.start import async_at_started

from .const import DOMAIN
from .coordinator import PoolCoverCoordinator
from .websocket_api import async_register_websocket_api

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.CAMERA,
    Platform.NUMBER,
    Platform.SENSOR,
]

CARD_URL = f"/{DOMAIN}/pool-cover-card.js"
_CARD_KEY = f"{DOMAIN}_card_registered"

type PoolCoverConfigEntry = ConfigEntry[PoolCoverCoordinator]


async def _async_serve_card(hass: HomeAssistant) -> None:
    """Expose the Lovelace card shipped with the integration, once."""
    if hass.data.get(_CARD_KEY):
        return
    hass.data[_CARD_KEY] = True
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                CARD_URL,
                str(Path(__file__).parent / "www" / "pool-cover-card.js"),
                cache_headers=False,
            )
        ]
    )
    add_extra_js_url(hass, CARD_URL)


async def async_setup_entry(hass: HomeAssistant, entry: PoolCoverConfigEntry) -> bool:
    """Set up one watched camera."""
    await _async_serve_card(hass)
    async_register_websocket_api(hass)

    coordinator = PoolCoverCoordinator(hass, entry)
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    # A camera is often not up yet when Home Assistant restarts, and no frame
    # is needed to create the entities. Taking the first measurement once the
    # startup is over keeps a slow camera from failing the setup; the entities
    # simply report that they do not know yet.
    entry.async_on_unload(async_at_started(hass, coordinator.async_first_refresh))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: PoolCoverConfigEntry) -> bool:
    """Tear down one watched camera."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_reload_entry(hass: HomeAssistant, entry: PoolCoverConfigEntry) -> None:
    """Reload after an options change, unless the card already applied it."""
    if entry.runtime_data.consume_skip_reload():
        return
    await hass.config_entries.async_reload(entry.entry_id)
