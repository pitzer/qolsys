"""Diagnostic sensor reporting the last error seen by the integration."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import QolsysEntity
from .hub import QolsysHub


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([QolsysLastError(hass.data[DOMAIN][entry.entry_id])])


class QolsysLastError(QolsysEntity, SensorEntity):
    _attr_translation_key = "last_error"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub: QolsysHub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_last_error"

    @property
    def native_value(self) -> Optional[datetime]:
        error = self._hub.state.last_exception
        return datetime.fromisoformat(error.at) if error else None

    @property
    def extra_state_attributes(self) -> dict:
        error = self._hub.state.last_exception
        return {
            'type': type(error).__name__ if error else None,
            'desc': str(error) if error else None,
        }
