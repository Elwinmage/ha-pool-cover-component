"""Binary sensor reporting whether the cover is over the water."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PoolCoverConfigEntry
from .entity import PoolCoverEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PoolCoverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the cover state."""
    async_add_entities([PoolCoverBinarySensor(entry.runtime_data)])


class PoolCoverBinarySensor(PoolCoverEntity, BinarySensorEntity):
    """On when the cover is deployed over the pool."""

    def __init__(self, coordinator) -> None:
        """Create the entity."""
        super().__init__(coordinator, "cover_deployed")

    @property
    def is_on(self) -> bool | None:
        """Return the filtered state, or None while it is undecided."""
        status = self.coordinator.data
        return None if status is None else status.deployed

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose why the detector answered what it answered."""
        status = self.coordinator.data
        if status is None:
            return {}
        return {
            "cover_type": status.cover_type,
            "score": round(status.detection.score, 4),
            "reason": status.detection.reason,
            "at_night": status.at_night,
            "regions": [region.as_dict() for region in status.detection.regions],
        }
