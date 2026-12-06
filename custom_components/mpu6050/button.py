"""Level calibration button for the MPU-6050."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Mpu6050ConfigEntry
from .coordinator import Mpu6050Coordinator
from .entity import Mpu6050Entity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Mpu6050ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the button."""
    async_add_entities([Mpu6050CalibrateButton(entry.runtime_data)])


class Mpu6050CalibrateButton(Mpu6050Entity, ButtonEntity):
    """Treat the current position as level (stand on level ground first)."""

    _attr_translation_key = "calibrate_level"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: Mpu6050Coordinator) -> None:
        """Initialize the button."""
        super().__init__(coordinator, "calibrate_level")

    async def async_press(self) -> None:
        """Measure and store the roll/pitch offsets."""
        await self.coordinator.async_calibrate_level()
