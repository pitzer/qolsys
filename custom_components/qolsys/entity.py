"""Base entity for Qolsys IQ Panel."""
from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .hub import QolsysHub


class QolsysEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: QolsysHub) -> None:
        self._hub = hub

    @property
    def device_info(self) -> DeviceInfo:
        return self._hub.device_info

    @property
    def available(self) -> bool:
        return self._hub.connected and self._is_present()

    def _is_present(self) -> bool:
        return True

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(async_dispatcher_connect(
            self.hass, self._hub.signal_update, self._handle_update))

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
