"""Camera entity showing what the detector sees."""

from __future__ import annotations

from homeassistant.components.camera import Camera
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PoolCoverConfigEntry
from .entity import PoolCoverEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PoolCoverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the debug view."""
    async_add_entities([PoolCoverDebugCamera(entry.runtime_data)])


class PoolCoverDebugCamera(PoolCoverEntity, Camera):
    """The last analysed frame with the classified pixels tinted.

    Cover pixels come out magenta, water pixels green and rejected ones
    orange, which turns a misplaced region or a stray reflection into
    something visible rather than a number to interpret.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_content_type = "image/png"

    def __init__(self, coordinator) -> None:
        """Create the entity."""
        PoolCoverEntity.__init__(self, coordinator, "debug")
        Camera.__init__(self)

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return the annotated frame."""
        return await self.coordinator.async_annotated_frame()
