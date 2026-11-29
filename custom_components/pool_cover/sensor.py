"""Sensors exposing the detector's confidence and its last verdict."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PoolCoverConfigEntry
from .entity import PoolCoverEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PoolCoverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the diagnostic sensors."""
    coordinator = entry.runtime_data
    async_add_entities([PoolCoverScoreSensor(coordinator), PoolCoverReasonSensor(coordinator)])


class PoolCoverScoreSensor(PoolCoverEntity, SensorEntity):
    """Share of the pool surface that matches the cover colour."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator) -> None:
        """Create the entity."""
        super().__init__(coordinator, "score")

    @property
    def native_value(self) -> float | None:
        """Return the score as a percentage."""
        status = self.coordinator.data
        return None if status is None else round(status.detection.score * 100, 1)


class PoolCoverReasonSensor(PoolCoverEntity, SensorEntity):
    """Why the last frame was decided, or why it was not."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator) -> None:
        """Create the entity."""
        super().__init__(coordinator, "reason")

    @property
    def native_value(self) -> str | None:
        """Return the reason reported by the tracker."""
        return self.coordinator.tracker.last_reason
