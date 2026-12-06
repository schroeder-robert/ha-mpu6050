"""The MPU-6050 integration (tilt and acceleration via I2C)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_ADDRESS, CONF_BUS
from .coordinator import Mpu6050Coordinator
from .device import Mpu6050

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.SENSOR]

type Mpu6050ConfigEntry = ConfigEntry[Mpu6050Coordinator]


async def async_setup_entry(hass: HomeAssistant, entry: Mpu6050ConfigEntry) -> bool:
    """Set up an MPU-6050 from a config entry."""
    device = Mpu6050(entry.data[CONF_BUS], entry.data[CONF_ADDRESS])
    coordinator = Mpu6050Coordinator(hass, entry, device)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await hass.async_add_executor_job(device.close)
        raise
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: Mpu6050ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await hass.async_add_executor_job(entry.runtime_data.device.close)
    return unloaded


async def _async_update_listener(
    hass: HomeAssistant, entry: Mpu6050ConfigEntry
) -> None:
    """Reload with the new options (offsets, axes, interval)."""
    await hass.config_entries.async_reload(entry.entry_id)
