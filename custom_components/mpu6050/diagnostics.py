"""Diagnostics for the MPU-6050."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from . import Mpu6050ConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: Mpu6050ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    chip = coordinator.device.chip_id
    return {
        "entry": dict(entry.data),
        "options": dict(entry.options),
        "chip_id": f"0x{chip:02x}" if chip is not None else None,
        "orientation": asdict(coordinator.orientation),
        "raw_sample": asdict(coordinator.last_sample)
        if coordinator.last_sample
        else None,
        "reading": asdict(coordinator.data) if coordinator.data else None,
    }
