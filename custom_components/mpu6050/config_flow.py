"""Config flow for the MPU-6050 integration."""

from __future__ import annotations

import glob
import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_ADDRESS,
    CONF_AXIS,
    CONF_BUS,
    CONF_FLIP,
    CONF_PITCH_OFFSET,
    CONF_ROLL_OFFSET,
    CONF_UPDATE_INTERVAL,
    CONF_YAW_OFFSET,
    DEFAULT_NAME,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MIN_UPDATE_INTERVAL,
)
from .device import Mpu6050
from .protocol import AXES

_LOGGER = logging.getLogger(__name__)

ADDRESSES = {"0x68": 0x68, "0x69": 0x69}


def _list_buses() -> list[SelectOptionDict]:
    buses = []
    for path in glob.glob("/dev/i2c-*"):
        if match := re.fullmatch(r"/dev/i2c-(\d+)", path):
            buses.append(int(match.group(1)))
    return [
        SelectOptionDict(value=str(b), label=f"/dev/i2c-{b}") for b in sorted(buses)
    ]


def _test_device(bus: int, address: int) -> int | None:
    device = Mpu6050(bus, address)
    try:
        device.read()
        return device.chip_id
    finally:
        device.close()


class Mpu6050ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for the MPU-6050."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select bus and address and verify the sensor answers."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                bus = int(user_input[CONF_BUS])
            except ValueError:
                errors[CONF_BUS] = "invalid_bus"
            else:
                address = ADDRESSES[user_input[CONF_ADDRESS]]
                await self.async_set_unique_id(f"{bus}_{address:02x}")
                self._abort_if_unique_id_configured()
                try:
                    chip = await self.hass.async_add_executor_job(
                        _test_device, bus, address
                    )
                except OSError as err:
                    _LOGGER.debug(
                        "No sensor on bus %s at 0x%02x: %s", bus, address, err
                    )
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected error")
                    errors["base"] = "unknown"
                else:
                    _LOGGER.debug("Found sensor with WHO_AM_I %s", chip)
                    return self.async_create_entry(
                        title=user_input.get(CONF_NAME) or DEFAULT_NAME,
                        data={CONF_BUS: bus, CONF_ADDRESS: address},
                    )

        buses = await self.hass.async_add_executor_job(_list_buses)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_BUS, default=buses[0]["value"] if buses else "1"
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=buses,
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(CONF_ADDRESS, default="0x68"): SelectSelector(
                    SelectSelectorConfig(
                        options=list(ADDRESSES), mode=SelectSelectorMode.LIST
                    )
                ),
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return Mpu6050OptionsFlow()


def _angle() -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=-180,
            max=180,
            step=0.01,
            unit_of_measurement="°",
            mode=NumberSelectorMode.BOX,
        )
    )


class Mpu6050OptionsFlow(OptionsFlow):
    """Mounting orientation and update interval."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        errors: dict[str, str] = {}
        if user_input is not None:
            mapped = [user_input[CONF_AXIS.format(a)] for a in AXES]
            if sorted(mapped) != sorted(AXES):
                errors["base"] = "invalid_mapping"
            else:
                return self.async_create_entry(data=user_input)

        options = self.config_entry.options
        fields: dict[Any, Any] = {
            vol.Required(
                CONF_UPDATE_INTERVAL,
                default=options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=MIN_UPDATE_INTERVAL,
                    max=60,
                    step=0.5,
                    unit_of_measurement="s",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_ROLL_OFFSET, default=options.get(CONF_ROLL_OFFSET, 0.0)
            ): _angle(),
            vol.Required(
                CONF_PITCH_OFFSET, default=options.get(CONF_PITCH_OFFSET, 0.0)
            ): _angle(),
            vol.Required(
                CONF_YAW_OFFSET, default=options.get(CONF_YAW_OFFSET, 0.0)
            ): _angle(),
        }
        for axis in AXES:
            fields[
                vol.Required(
                    CONF_AXIS.format(axis),
                    default=options.get(CONF_AXIS.format(axis), axis),
                )
            ] = SelectSelector(
                SelectSelectorConfig(
                    options=list(AXES), mode=SelectSelectorMode.DROPDOWN
                )
            )
            fields[
                vol.Required(
                    CONF_FLIP.format(axis),
                    default=options.get(CONF_FLIP.format(axis), False),
                )
            ] = BooleanSelector()
        schema = vol.Schema(fields)
        if user_input is not None:
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
