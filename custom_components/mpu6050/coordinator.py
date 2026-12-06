"""Data update coordinator for the MPU-6050."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CALIBRATION_SAMPLES,
    CALIBRATION_SPACING,
    CONF_AXIS,
    CONF_FLIP,
    CONF_PITCH_OFFSET,
    CONF_ROLL_OFFSET,
    CONF_UPDATE_INTERVAL,
    CONF_YAW_OFFSET,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_SAMPLE_SPACING,
    SAMPLES_PER_UPDATE,
)
from .device import Mpu6050
from .protocol import AXES, Orientation, Reading, Sample, level_offsets, process

if TYPE_CHECKING:
    from . import Mpu6050ConfigEntry

_LOGGER = logging.getLogger(__name__)


def orientation_from_options(options: dict[str, Any]) -> Orientation:
    """Build the mounting orientation from the entry options."""
    return Orientation(
        roll_offset=float(options.get(CONF_ROLL_OFFSET, 0.0)),
        pitch_offset=float(options.get(CONF_PITCH_OFFSET, 0.0)),
        yaw_offset=float(options.get(CONF_YAW_OFFSET, 0.0)),
        mapping={a: options.get(CONF_AXIS.format(a), a) for a in AXES},
        flip={a: bool(options.get(CONF_FLIP.format(a), False)) for a in AXES},
    )


class Mpu6050Coordinator(DataUpdateCoordinator[Reading]):
    """Reads and averages samples, then converts them to vehicle values."""

    config_entry: Mpu6050ConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: Mpu6050ConfigEntry, device: Mpu6050
    ) -> None:
        """Initialize the coordinator."""
        interval = float(
            entry.options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval),
        )
        self.device = device
        self.orientation = orientation_from_options(entry.options)
        self._spacing = min(MAX_SAMPLE_SPACING, interval / (2 * SAMPLES_PER_UPDATE))
        self.last_sample: Sample | None = None

    async def _async_update_data(self) -> Reading:
        try:
            sample = await self.hass.async_add_executor_job(
                self.device.read_average, SAMPLES_PER_UPDATE, self._spacing
            )
        except OSError as err:
            raise UpdateFailed(f"I2C error: {err}") from err
        self.last_sample = sample
        return process(sample, self.orientation)

    async def async_calibrate_level(self) -> None:
        """Store offsets that make the current position read as level."""
        try:
            sample = await self.hass.async_add_executor_job(
                self.device.read_average, CALIBRATION_SAMPLES, CALIBRATION_SPACING
            )
        except OSError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="i2c_error",
                translation_placeholders={"error": str(err)},
            ) from err
        roll, pitch = level_offsets(sample.accel)
        _LOGGER.info("Level calibration: roll %.2f°, pitch %.2f°", roll, pitch)
        # The update listener reloads the entry with the new offsets.
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            options={
                **self.config_entry.options,
                CONF_ROLL_OFFSET: round(roll, 2),
                CONF_PITCH_OFFSET: round(pitch, 2),
            },
        )
