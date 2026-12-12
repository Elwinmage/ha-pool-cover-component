"""Sensors exposing the detector's confidence and its last verdict."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PoolCoverConfigEntry
from .const import COVER_TYPES
from .entity import PoolCoverEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PoolCoverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the diagnostic sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            PoolCoverScoreSensor(coordinator),
            PoolCoverTypeSensor(coordinator),
            PoolCoverReasonSensor(coordinator),
        ]
    )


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


class PoolCoverTypeSensor(PoolCoverEntity, SensorEntity):
    """Which kind of cover lies on the water, when one does.

    Follows the filtered state rather than the last frame: it has a value only
    while the cover is reported deployed, so a dashboard or the house view can
    draw the right cover without second-guessing the binary sensor.
    """

    _attr_device_class = SensorDeviceClass.ENUM

    def __init__(self, coordinator) -> None:
        """Create the entity."""
        super().__init__(coordinator, "cover_type")
        self._attr_options = list(COVER_TYPES)

    @property
    def native_value(self) -> str | None:
        """Return the kind of cover, or None while the pool is not covered."""
        status = self.coordinator.data
        return None if status is None else status.cover_type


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
