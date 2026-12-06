"""Config flow for Qolsys IQ Panel."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.config_entries import ConfigFlow
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.config_entries import OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_ARM_AWAY_BYPASS
from .const import CONF_ARM_AWAY_EXIT_DELAY
from .const import CONF_ARM_STAY_BYPASS
from .const import CONF_ARM_STAY_EXIT_DELAY
from .const import CONF_CODE_ARM_REQUIRED
from .const import CONF_CODE_DISARM_REQUIRED
from .const import CONF_CODE_TRIGGER_REQUIRED
from .const import CONF_DEFAULT_SENSOR_DEVICE_CLASS
from .const import CONF_DEFAULT_TRIGGER_COMMAND
from .const import CONF_DEVICE_NAME
from .const import CONF_ENABLE_STATIC_SENSORS
from .const import CONF_HA_USER_CODE
from .const import CONF_PANEL_HOST
from .const import CONF_PANEL_PORT
from .const import CONF_PANEL_TOKEN
from .const import CONF_PANEL_USER_CODE
from .const import DEFAULT_DEVICE_NAME
from .const import DEFAULT_OPTIONS
from .const import DEFAULT_PORT
from .const import DOMAIN
from .const import TRIGGER_COMMANDS
from .qolsys.socket import check_connection
from .qolsys.socket import create_ssl_context

LOGGER = logging.getLogger(__name__)

OPTIONAL_STRINGS = (CONF_PANEL_USER_CODE, CONF_HA_USER_CODE)
OPTIONAL_NUMBERS = (CONF_ARM_AWAY_EXIT_DELAY, CONF_ARM_STAY_EXIT_DELAY)


def _text(password: bool = False):
    return selector.TextSelector(selector.TextSelectorConfig(
        type=selector.TextSelectorType.PASSWORD if password
        else selector.TextSelectorType.TEXT))


def _delay():
    return selector.NumberSelector(selector.NumberSelectorConfig(
        min=0, max=600, mode=selector.NumberSelectorMode.BOX,
        unit_of_measurement="s"))


def _suggest(key: str, defaults: dict):
    value = defaults.get(key)
    return {"suggested_value": value} if value is not None else None


def _options_schema(defaults: dict) -> vol.Schema:
    return vol.Schema({
        vol.Optional(CONF_PANEL_USER_CODE,
                     description=_suggest(CONF_PANEL_USER_CODE, defaults)):
            _text(password=True),
        vol.Optional(CONF_HA_USER_CODE,
                     description=_suggest(CONF_HA_USER_CODE, defaults)):
            _text(password=True),
        vol.Required(CONF_CODE_ARM_REQUIRED,
                     default=defaults[CONF_CODE_ARM_REQUIRED]): bool,
        vol.Required(CONF_CODE_DISARM_REQUIRED,
                     default=defaults[CONF_CODE_DISARM_REQUIRED]): bool,
        vol.Required(CONF_CODE_TRIGGER_REQUIRED,
                     default=defaults[CONF_CODE_TRIGGER_REQUIRED]): bool,
        vol.Required(CONF_DEFAULT_TRIGGER_COMMAND,
                     default=defaults[CONF_DEFAULT_TRIGGER_COMMAND]):
            selector.SelectSelector(selector.SelectSelectorConfig(
                options=TRIGGER_COMMANDS,
                mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Optional(CONF_ARM_AWAY_EXIT_DELAY,
                     description=_suggest(CONF_ARM_AWAY_EXIT_DELAY, defaults)):
            _delay(),
        vol.Optional(CONF_ARM_STAY_EXIT_DELAY,
                     description=_suggest(CONF_ARM_STAY_EXIT_DELAY, defaults)):
            _delay(),
        vol.Required(CONF_ARM_AWAY_BYPASS,
                     default=bool(defaults[CONF_ARM_AWAY_BYPASS])): bool,
        vol.Required(CONF_ARM_STAY_BYPASS,
                     default=bool(defaults[CONF_ARM_STAY_BYPASS])): bool,
        vol.Required(CONF_DEFAULT_SENSOR_DEVICE_CLASS,
                     default=defaults[CONF_DEFAULT_SENSOR_DEVICE_CLASS]):
            selector.SelectSelector(selector.SelectSelectorConfig(
                options=[c.value for c in BinarySensorDeviceClass],
                mode=selector.SelectSelectorMode.DROPDOWN)),
        vol.Required(CONF_ENABLE_STATIC_SENSORS,
                     default=defaults[CONF_ENABLE_STATIC_SENSORS]): bool,
    })


def validate_options(options: dict) -> dict[str, str]:
    """Returns the form errors for the options, empty if they are valid."""
    errors = {}
    if not options.get(CONF_PANEL_USER_CODE):
        if options.get(CONF_HA_USER_CODE):
            errors[CONF_HA_USER_CODE] = "ha_code_without_panel_code"
        for key in (CONF_CODE_ARM_REQUIRED, CONF_CODE_TRIGGER_REQUIRED):
            if options.get(key):
                errors[key] = "code_required_without_panel_code"
    return errors


def clean_options(user_input: dict) -> dict:
    cleaned = {}
    for key, value in user_input.items():
        if key in OPTIONAL_STRINGS and not value:
            continue
        if key in OPTIONAL_NUMBERS:
            value = int(value)
        cleaned[key] = value
    return cleaned


class QolsysGatewayConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return QolsysGatewayOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_PANEL_HOST].strip()
            await self.async_set_unique_id(host.lower())
            self._abort_if_unique_id_configured()

            ssl_context = await self.hass.async_add_executor_job(
                create_ssl_context)
            try:
                await check_connection(
                    host, user_input[CONF_PANEL_PORT],
                    user_input[CONF_PANEL_TOKEN], ssl_context)
            except Exception:  # noqa: BLE001
                LOGGER.debug("Unable to connect to the panel", exc_info=True)
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_DEVICE_NAME],
                    data={
                        CONF_PANEL_HOST: host,
                        CONF_PANEL_PORT: int(user_input[CONF_PANEL_PORT]),
                        CONF_PANEL_TOKEN: user_input[CONF_PANEL_TOKEN],
                        CONF_DEVICE_NAME: user_input[CONF_DEVICE_NAME],
                    },
                )

        defaults = user_input or {}
        schema = vol.Schema({
            vol.Required(CONF_PANEL_HOST,
                         default=defaults.get(CONF_PANEL_HOST, vol.UNDEFINED)):
                str,
            vol.Required(CONF_PANEL_PORT,
                         default=defaults.get(CONF_PANEL_PORT, DEFAULT_PORT)):
                vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            vol.Required(CONF_PANEL_TOKEN,
                         default=defaults.get(CONF_PANEL_TOKEN, vol.UNDEFINED)):
                _text(password=True),
            vol.Required(CONF_DEVICE_NAME,
                         default=defaults.get(CONF_DEVICE_NAME,
                                              DEFAULT_DEVICE_NAME)): str,
        })
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors)


class QolsysGatewayOptionsFlow(OptionsFlow):
    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = validate_options(user_input)
            if not errors:
                return self.async_create_entry(
                    data=clean_options(user_input))

        defaults = {**DEFAULT_OPTIONS, **self.config_entry.options,
                    **(user_input or {})}
        return self.async_show_form(
            step_id="init", data_schema=_options_schema(defaults),
            errors=errors)
