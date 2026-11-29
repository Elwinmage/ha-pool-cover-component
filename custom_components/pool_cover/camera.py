"""Camera entities showing what the detector works on, and what it sees.

Two views rather than one: the card needs the plain frame to outline the pool
and to pick colours on, and that frame is not the camera's live stream -- at
night it is the one taken with the spotlight on, which is the only one worth
clicking.
"""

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
    """Set up the two views."""
    coordinator = entry.runtime_data
    async_add_entities([PoolCoverFrameCamera(coordinator), PoolCoverDebugCamera(coordinator)])


class PoolCoverFrameCamera(PoolCoverEntity, Camera):
    """The last frame the detector actually analysed.

    Lit by the spotlight when it was taken at night, which is what makes it
    usable for outlining the pool and picking reference colours.
    """

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        """Create the entity."""
        PoolCoverEntity.__init__(self, coordinator, "frame")
        Camera.__init__(self)

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return the raw frame."""
        return self.coordinator.last_frame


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
