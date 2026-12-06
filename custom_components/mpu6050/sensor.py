"""Sensors for the MPU-6050."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import DEGREE, EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import Mpu6050ConfigEntry
from .coordinator import Mpu6050Coordinator
from .entity import Mpu6050Entity
from .protocol import Reading

PARALLEL_UPDATES = 0

UNIT_G = "g"
UNIT_DEGREES_PER_SECOND = "°/s"


@dataclass(frozen=True, kw_only=True)
class Mpu6050SensorDescription(SensorEntityDescription):
    """Sensor description with a value getter.

    Values are rounded so that sensor noise below the display precision does
    not create a new state (and recorder row) on every update.
    """

    value_fn: Callable[[Reading], float]
    digits: int


def _force(axis: int, name: str) -> Mpu6050SensorDescription:
    return Mpu6050SensorDescription(
        key=f"force_{name}",
        translation_key=f"force_{name}",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UNIT_G,
        digits=2,
        value_fn=lambda r: r.force[axis],
    )


def _rotation(axis: int, name: str) -> Mpu6050SensorDescription:
    return Mpu6050SensorDescription(
        key=f"rotation_{name}",
        translation_key=f"rotation_{name}",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UNIT_DEGREES_PER_SECOND,
        entity_registry_enabled_default=False,
        digits=1,
        value_fn=lambda r: r.rotation[axis],
    )


SENSORS: tuple[Mpu6050SensorDescription, ...] = (
    Mpu6050SensorDescription(
        key="tilt_x",
        translation_key="tilt_x",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=DEGREE,
        digits=1,
        value_fn=lambda r: r.tilt_x,
    ),
    Mpu6050SensorDescription(
        key="tilt_y",
        translation_key="tilt_y",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=DEGREE,
        digits=1,
        value_fn=lambda r: r.tilt_y,
    ),
    _force(0, "x"),
    _force(1, "y"),
    _force(2, "z"),
    _rotation(0, "x"),
    _rotation(1, "y"),
    _rotation(2, "z"),
    Mpu6050SensorDescription(
        key="temperature",
        translation_key="chip_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        digits=1,
        value_fn=lambda r: r.temperature,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: Mpu6050ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(Mpu6050Sensor(coordinator, d) for d in SENSORS)


class Mpu6050Sensor(Mpu6050Entity, SensorEntity):
    """A measured value in the vehicle frame."""

    entity_description: Mpu6050SensorDescription

    def __init__(
        self, coordinator: Mpu6050Coordinator, description: Mpu6050SensorDescription
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_suggested_display_precision = description.digits

    @property
    def native_value(self) -> float:
        """Return the rounded value."""
        description = self.entity_description
        value = round(description.value_fn(self.coordinator.data), description.digits)
        return value + 0.0  # turns -0.0 into 0.0
