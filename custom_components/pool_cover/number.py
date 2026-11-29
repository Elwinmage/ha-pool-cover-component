"""The colour tolerance, exposed so it can be tuned live."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import PoolCoverConfigEntry
from .const import CONF_TOLERANCE, MAX_REJECT_DISTANCE, MIN_REJECT_DISTANCE
from .entity import PoolCoverEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: PoolCoverConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the tolerance control."""
    async_add_entities([PoolCoverToleranceNumber(entry.runtime_data)])


class PoolCoverToleranceNumber(PoolCoverEntity, NumberEntity):
    """How far a pixel may sit from a reference colour and still count.

    Too tight and every pixel is rejected as unknown; too wide and foreign
    colours -- a grey sky reflected on the water, wet leaves -- get counted as
    one surface or the other.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.SLIDER
    _attr_native_min_value = MIN_REJECT_DISTANCE
    _attr_native_max_value = MAX_REJECT_DISTANCE
    _attr_native_step = 0.001
    _attr_suggested_display_precision = 3

    def __init__(self, coordinator) -> None:
        """Create the entity."""
        super().__init__(coordinator, "tolerance")

    @property
    def available(self) -> bool:
        """Stay usable even when the camera is down: this is a setting."""
        return True

    @property
    def native_value(self) -> float:
        """Return the stored tolerance."""
        return self.coordinator.tolerance

    async def async_set_native_value(self, value: float) -> None:
        """Store a new tolerance and re-run the detection."""
        await self.coordinator.async_store(**{CONF_TOLERANCE: value})
