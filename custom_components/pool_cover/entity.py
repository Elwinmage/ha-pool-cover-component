"""Shared base for every pool_cover entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PoolCoverCoordinator


class PoolCoverEntity(CoordinatorEntity[PoolCoverCoordinator]):
    """An entity tied to one watched camera."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: PoolCoverCoordinator, key: str) -> None:
        """Attach the entity to the entry's service device."""
        super().__init__(coordinator)
        entry = coordinator.entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Pool Cover Detection",
            model=coordinator.camera_entity_id,
            entry_type=DeviceEntryType.SERVICE,
        )
