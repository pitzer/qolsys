"""Alarm control panel entities (one per partition of the Qolsys panel)."""
from __future__ import annotations

import logging
from typing import Optional

import voluptuous as vol

from homeassistant.components.alarm_control_panel import AlarmControlPanelEntity
from homeassistant.components.alarm_control_panel import AlarmControlPanelEntityFeature
from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.components.alarm_control_panel import CodeFormat
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_platform
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
import homeassistant.helpers.config_validation as cv

from .const import ALARM_TYPES
from .const import ATTR_ALARM_TYPE
from .const import CONF_ARM_AWAY_BYPASS
from .const import CONF_ARM_AWAY_EXIT_DELAY
from .const import CONF_ARM_STAY_BYPASS
from .const import CONF_ARM_STAY_EXIT_DELAY
from .const import CONF_CODE_ARM_REQUIRED
from .const import CONF_CODE_DISARM_REQUIRED
from .const import CONF_CODE_TRIGGER_REQUIRED
from .const import CONF_DEFAULT_TRIGGER_COMMAND
from .const import CONF_HA_USER_CODE
from .const import CONF_PANEL_USER_CODE
from .const import DOMAIN
from .const import SERVICE_TRIGGER
from .entity import QolsysEntity
from .hub import QolsysHub
from .qolsys.actions import QolsysActionArmAway
from .qolsys.actions import QolsysActionArmStay
from .qolsys.actions import QolsysActionDisarm
from .qolsys.actions import QolsysActionTrigger
from .qolsys.codes import resolve_panel_code
from .qolsys.exceptions import InvalidUserCodeException
from .qolsys.exceptions import MissingUserCodeException

LOGGER = logging.getLogger(__name__)

QOLSYS_TO_HA_STATE = {
    'DISARM': AlarmControlPanelState.DISARMED,
    'ARM_STAY': AlarmControlPanelState.ARMED_HOME,
    'ARM_AWAY': AlarmControlPanelState.ARMED_AWAY,
    'ENTRY_DELAY': AlarmControlPanelState.PENDING,
    'ALARM': AlarmControlPanelState.TRIGGERED,
    'EXIT_DELAY': AlarmControlPanelState.ARMING,
    'ARM-AWAY-EXIT-DELAY': AlarmControlPanelState.ARMING,
    'ARM-STAY-EXIT-DELAY': AlarmControlPanelState.ARMING,
}

TRIGGER_COMMAND_TO_ALARM_TYPE = {
    'TRIGGER': QolsysActionTrigger.ALARM_TYPE_POLICE,
    'TRIGGER_POLICE': QolsysActionTrigger.ALARM_TYPE_POLICE,
    'TRIGGER_FIRE': QolsysActionTrigger.ALARM_TYPE_FIRE,
    'TRIGGER_AUXILIARY': QolsysActionTrigger.ALARM_TYPE_AUXILIARY,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    hub: QolsysHub = hass.data[DOMAIN][entry.entry_id]
    known: set[int] = set()

    @callback
    def _add_partitions() -> None:
        new = []
        for partition in hub.state.partitions:
            if partition.id not in known:
                known.add(partition.id)
                new.append(QolsysAlarmControlPanel(hub, partition.id))
        if new:
            async_add_entities(new)

    _add_partitions()
    entry.async_on_unload(async_dispatcher_connect(
        hass, hub.signal_new_entities, _add_partitions))

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_TRIGGER,
        {
            vol.Optional(ATTR_ALARM_TYPE): vol.In(ALARM_TYPES),
            vol.Optional("code"): cv.string,
        },
        "async_trigger_alarm_type",
    )


class QolsysAlarmControlPanel(QolsysEntity, AlarmControlPanelEntity):
    _attr_supported_features = (
        AlarmControlPanelEntityFeature.ARM_HOME |
        AlarmControlPanelEntityFeature.ARM_AWAY |
        AlarmControlPanelEntityFeature.TRIGGER
    )

    def __init__(self, hub: QolsysHub, partition_id: int) -> None:
        super().__init__(hub)
        self._partition_id = partition_id
        self._attr_unique_id = f"{hub.entry.entry_id}_p{partition_id}"

    @property
    def _partition(self):
        return self._hub.partition(self._partition_id)

    def _is_present(self) -> bool:
        return self._partition is not None

    @property
    def _options(self) -> dict:
        return self._hub.options

    def _int_option(self, key: str) -> Optional[int]:
        value = self._options.get(key)
        return None if value is None else int(value)

    @property
    def _secure_arm(self) -> bool:
        partition = self._partition
        return bool(partition and partition.secure_arm)

    # Without a code configured for the panel, the user has to type it in
    # Home Assistant for every action requiring it
    @property
    def _disarm_code_required(self) -> bool:
        return (self._options[CONF_CODE_DISARM_REQUIRED] or
                not self._options[CONF_PANEL_USER_CODE])

    @property
    def _arm_code_required(self) -> bool:
        return (self._options[CONF_CODE_ARM_REQUIRED] or
                (self._secure_arm and not self._options[CONF_PANEL_USER_CODE]))

    @property
    def _trigger_code_required(self) -> bool:
        return (self._options[CONF_CODE_TRIGGER_REQUIRED] or
                (self._secure_arm and not self._options[CONF_PANEL_USER_CODE]))

    @property
    def name(self) -> Optional[str]:
        partition = self._partition
        return partition.name if partition else None

    @property
    def code_arm_required(self) -> bool:
        return self._arm_code_required

    @property
    def code_format(self) -> Optional[CodeFormat]:
        if not (self._disarm_code_required or self._arm_code_required or
                self._trigger_code_required):
            return None

        code = (self._options[CONF_HA_USER_CODE] or
                self._options[CONF_PANEL_USER_CODE])
        if code is None or code.isdigit():
            return CodeFormat.NUMBER
        return CodeFormat.TEXT

    @property
    def alarm_state(self) -> Optional[AlarmControlPanelState]:
        partition = self._partition
        if partition is None:
            return None

        state = QOLSYS_TO_HA_STATE.get(partition.status)
        if state is None:
            LOGGER.warning("Unsupported partition status '%s'", partition.status)
        return state

    @property
    def extra_state_attributes(self) -> dict:
        partition = self._partition
        if partition is None:
            return {}
        return {
            'secure_arm': partition.secure_arm,
            'alarm_type': partition.alarm_type,
            'last_error_type': partition.last_error_type,
            'last_error_desc': partition.last_error_desc,
            'last_error_at': partition.last_error_at,
            'disarm_failed': partition.disarm_failed,
        }

    def _panel_code(self, code, code_required, panel_code_required) -> str:
        try:
            return resolve_panel_code(
                provided=code,
                panel_code=self._options[CONF_PANEL_USER_CODE],
                ha_code=self._options[CONF_HA_USER_CODE],
                code_required=code_required,
                panel_code_required=panel_code_required,
            )
        except (InvalidUserCodeException, MissingUserCodeException) as err:
            raise ServiceValidationError(str(err)) from err

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        panel_code = self._panel_code(code, self._disarm_code_required, True)
        await self._hub.async_send(QolsysActionDisarm(
            partition_id=self._partition_id, panel_code=panel_code))

    async def async_alarm_arm_home(self, code: str | None = None) -> None:
        panel_code = self._panel_code(
            code, self._arm_code_required, self._secure_arm)
        await self._hub.async_send(QolsysActionArmStay(
            partition_id=self._partition_id,
            panel_code=panel_code,
            delay=self._int_option(CONF_ARM_STAY_EXIT_DELAY),
            bypass=self._options[CONF_ARM_STAY_BYPASS] or None,
        ))

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        panel_code = self._panel_code(
            code, self._arm_code_required, self._secure_arm)
        await self._hub.async_send(QolsysActionArmAway(
            partition_id=self._partition_id,
            panel_code=panel_code,
            delay=self._int_option(CONF_ARM_AWAY_EXIT_DELAY),
            bypass=self._options[CONF_ARM_AWAY_BYPASS] or None,
        ))

    async def async_alarm_trigger(self, code: str | None = None) -> None:
        alarm_type = TRIGGER_COMMAND_TO_ALARM_TYPE.get(
            self._options[CONF_DEFAULT_TRIGGER_COMMAND],
            QolsysActionTrigger.ALARM_TYPE_POLICE)
        await self._trigger(alarm_type, code)

    async def async_trigger_alarm_type(self, alarm_type: str | None = None,
                                       code: str | None = None) -> None:
        if alarm_type is None:
            await self.async_alarm_trigger(code)
        else:
            await self._trigger(alarm_type.upper(), code)

    async def _trigger(self, alarm_type: str, code: str | None) -> None:
        self._panel_code(code, self._trigger_code_required, False)
        await self._hub.async_send(QolsysActionTrigger(
            partition_id=self._partition_id, alarm_type=alarm_type))
