"""Binary sensors for the zones of the Qolsys panel."""
from __future__ import annotations

import logging
from typing import Optional

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_DEFAULT_SENSOR_DEVICE_CLASS
from .const import CONF_ENABLE_STATIC_SENSORS
from .const import DOMAIN
from .entity import QolsysEntity
from .hub import QolsysHub
from .qolsys.sensors import QolsysSensor
from .qolsys.sensors import QolsysSensorAuxiliaryPendant
from .qolsys.sensors import QolsysSensorBluetooth
from .qolsys.sensors import QolsysSensorCODetector
from .qolsys.sensors import QolsysSensorDoorWindow
from .qolsys.sensors import QolsysSensorDoorbell
from .qolsys.sensors import QolsysSensorFreeze
from .qolsys.sensors import QolsysSensorGlassBreak
from .qolsys.sensors import QolsysSensorHeat
from .qolsys.sensors import QolsysSensorKeyFob
from .qolsys.sensors import QolsysSensorKeypad
from .qolsys.sensors import QolsysSensorMotion
from .qolsys.sensors import QolsysSensorShock
from .qolsys.sensors import QolsysSensorSiren
from .qolsys.sensors import QolsysSensorSmokeDetector
from .qolsys.sensors import QolsysSensorTakeoverModule
from .qolsys.sensors import QolsysSensorTamperSensor
from .qolsys.sensors import QolsysSensorTemperature
from .qolsys.sensors import QolsysSensorTilt
from .qolsys.sensors import QolsysSensorTranslator
from .qolsys.sensors import QolsysSensorWater
from .qolsys.sensors import _QolsysSensorWithoutUpdates

LOGGER = logging.getLogger(__name__)

QOLSYS_TO_HA_DEVICE_CLASS = {
    QolsysSensorAuxiliaryPendant: BinarySensorDeviceClass.SAFETY,
    QolsysSensorBluetooth: BinarySensorDeviceClass.PRESENCE,
    QolsysSensorCODetector: BinarySensorDeviceClass.GAS,
    QolsysSensorDoorWindow: BinarySensorDeviceClass.DOOR,
    QolsysSensorDoorbell: BinarySensorDeviceClass.SOUND,
    QolsysSensorFreeze: BinarySensorDeviceClass.COLD,
    QolsysSensorGlassBreak: BinarySensorDeviceClass.VIBRATION,
    QolsysSensorHeat: BinarySensorDeviceClass.HEAT,
    QolsysSensorKeyFob: BinarySensorDeviceClass.SAFETY,
    QolsysSensorKeypad: BinarySensorDeviceClass.SAFETY,
    QolsysSensorMotion: BinarySensorDeviceClass.MOTION,
    QolsysSensorShock: BinarySensorDeviceClass.VIBRATION,
    QolsysSensorSiren: BinarySensorDeviceClass.SAFETY,
    QolsysSensorSmokeDetector: BinarySensorDeviceClass.SMOKE,
    QolsysSensorTakeoverModule: BinarySensorDeviceClass.SAFETY,
    QolsysSensorTamperSensor: BinarySensorDeviceClass.TAMPER,
    QolsysSensorTemperature: BinarySensorDeviceClass.HEAT,
    QolsysSensorTilt: BinarySensorDeviceClass.GARAGE_DOOR,
    QolsysSensorTranslator: BinarySensorDeviceClass.SAFETY,
    QolsysSensorWater: BinarySensorDeviceClass.MOISTURE,
}


def device_class_for(sensor: QolsysSensor, default: Optional[str]):
    for base in type(sensor).mro():
        device_class = QOLSYS_TO_HA_DEVICE_CLASS.get(base)
        if device_class:
            return device_class

    LOGGER.warning("Unable to find a device class for sensor type %s, "
                   "defaulting to '%s'", type(sensor).__name__, default)
    return BinarySensorDeviceClass(default) if default else None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    hub: QolsysHub = hass.data[DOMAIN][entry.entry_id]
    known: set[str] = set()

    @callback
    def _add_sensors() -> None:
        new = []
        for partition in hub.state.partitions:
            for sensor in partition.sensors:
                key = hub.sensor_key(sensor)
                if key not in known:
                    known.add(key)
                    new.append(QolsysBinarySensor(hub, key, sensor))
        if new:
            async_add_entities(new)

    _add_sensors()
    entry.async_on_unload(async_dispatcher_connect(
        hass, hub.signal_new_entities, _add_sensors))


class QolsysBinarySensor(QolsysEntity, BinarySensorEntity):
    def __init__(self, hub: QolsysHub, key: str, sensor: QolsysSensor) -> None:
        super().__init__(hub)
        self._key = key
        self._attr_unique_id = f"{hub.entry.entry_id}_s{key}"
        self._attr_device_class = device_class_for(
            sensor, hub.options[CONF_DEFAULT_SENSOR_DEVICE_CLASS])
        self._attr_entity_registry_enabled_default = (
            hub.options[CONF_ENABLE_STATIC_SENSORS] or
            not isinstance(sensor, _QolsysSensorWithoutUpdates))

    @property
    def _sensor(self) -> Optional[QolsysSensor]:
        return self._hub.sensor(self._key)

    def _is_present(self) -> bool:
        return self._sensor is not None

    @property
    def name(self) -> Optional[str]:
        sensor = self._sensor
        return sensor.name if sensor else None

    @property
    def is_on(self) -> Optional[bool]:
        sensor = self._sensor
        return sensor.is_open if sensor else None

    @property
    def extra_state_attributes(self) -> dict:
        sensor = self._sensor
        if sensor is None:
            return {}
        return {k: getattr(sensor, k) for k in sensor.ATTRIBUTES}
