"""Connection to the Qolsys panel and state shared by the entities."""
from __future__ import annotations

import logging
from typing import Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import CONF_DEVICE_NAME
from .const import CONF_PANEL_HOST
from .const import CONF_PANEL_PORT
from .const import CONF_PANEL_TOKEN
from .const import DEFAULT_DEVICE_NAME
from .const import DEFAULT_OPTIONS
from .const import DOMAIN
from .qolsys.actions import QolsysAction
from .qolsys.events import QolsysEvent
from .qolsys.events import QolsysEventAlarm
from .qolsys.events import QolsysEventArming
from .qolsys.events import QolsysEventError
from .qolsys.events import QolsysEventInfoSecureArm
from .qolsys.events import QolsysEventInfoSummary
from .qolsys.events import QolsysEventZoneEventActive
from .qolsys.events import QolsysEventZoneEventAdd
from .qolsys.events import QolsysEventZoneEventUpdate
from .qolsys.exceptions import QolsysException
from .qolsys.partition import QolsysPartition
from .qolsys.sensors import QolsysSensor
from .qolsys.socket import QolsysSocket
from .qolsys.socket import create_ssl_context
from .qolsys.state import QolsysState
from .utils import normalize_name_to_id

LOGGER = logging.getLogger(__name__)


class QolsysHub:
    """Owns the socket to the panel and the in-memory state of the panel."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.options = {**DEFAULT_OPTIONS, **entry.data, **entry.options}

        self.state = QolsysState()
        self.connected = False

        self._socket: Optional[QolsysSocket] = None
        self._tasks = []

        self.state.register(self, callback=self._state_update)

    @property
    def signal_update(self) -> str:
        return f"{DOMAIN}_{self.entry.entry_id}_update"

    @property
    def signal_new_entities(self) -> str:
        return f"{DOMAIN}_{self.entry.entry_id}_new_entities"

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=self.options.get(CONF_DEVICE_NAME, DEFAULT_DEVICE_NAME),
            manufacturer="Qolsys",
            model="IQ Panel",
        )

    async def async_start(self) -> None:
        # Creating an SSL context loads certificates, which is blocking
        ssl_context = await self.hass.async_add_executor_job(create_ssl_context)

        self._socket = QolsysSocket(
            hostname=self.options[CONF_PANEL_HOST],
            port=self.options[CONF_PANEL_PORT],
            token=self.options[CONF_PANEL_TOKEN],
            callback=self._on_event,
            connected_callback=self._on_connected,
            disconnected_callback=self._on_disconnected,
            ssl_context=ssl_context,
        )
        self._tasks = [
            self.entry.async_create_background_task(
                self.hass, self._socket.listen(), f"{DOMAIN} listen"),
            self.entry.async_create_background_task(
                self.hass, self._socket.keep_alive(), f"{DOMAIN} keep alive"),
        ]

    async def async_stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        self._tasks = []
        self.connected = False

    async def async_send(self, action: QolsysAction) -> None:
        if self._socket is None:
            raise RuntimeError("Not connected to the panel")
        await self._socket.send(action)

    # Lookup helpers used by the entities, since the state objects are
    # replaced whenever the panel sends a new summary
    def partition(self, partition_id: int) -> Optional[QolsysPartition]:
        return self.state.partition(partition_id)

    def sensor_key(self, sensor: QolsysSensor) -> str:
        return normalize_name_to_id(sensor.unique_id)

    def sensor(self, key: str) -> Optional[QolsysSensor]:
        for partition in self.state.partitions:
            for sensor in partition.sensors:
                if self.sensor_key(sensor) == key:
                    return sensor
        return None

    @callback
    def _notify_update(self) -> None:
        async_dispatcher_send(self.hass, self.signal_update)

    @callback
    def _notify_new_entities(self) -> None:
        async_dispatcher_send(self.hass, self.signal_new_entities)

    @callback
    def _state_update(self, state, change, prev_value=None, new_value=None):
        if change == QolsysState.NOTIFY_UPDATE_PARTITIONS:
            for partition in state.partitions:
                partition.register(self, callback=self._partition_update)
                for sensor in partition.sensors:
                    sensor.register(self, callback=self._sensor_update)
            self._notify_new_entities()
        self._notify_update()

    @callback
    def _partition_update(self, partition, change, prev_value=None,
                          new_value=None):
        if change == QolsysPartition.NOTIFY_ADD_SENSOR:
            new_value.register(self, callback=self._sensor_update)
            self._notify_new_entities()
        self._notify_update()

    @callback
    def _sensor_update(self, sensor, change, prev_value=None, new_value=None):
        self._notify_update()

    async def _on_connected(self) -> None:
        LOGGER.debug("Connected to the Qolsys panel")
        self.connected = True
        self._notify_update()

    async def _on_disconnected(self) -> None:
        LOGGER.debug("Disconnected from the Qolsys panel")
        self.connected = False
        self._notify_update()

    async def _on_event(self, event: QolsysEvent) -> None:
        LOGGER.debug("Event from the Qolsys panel: %s", event)
        try:
            self._handle_event(event)
        except QolsysException:
            LOGGER.exception("Error while handling event %s", event)

    def _handle_event(self, event: QolsysEvent) -> None:
        state = self.state

        if isinstance(event, QolsysEventInfoSummary):
            state.update(event)

        elif isinstance(event, QolsysEventInfoSecureArm):
            partition = self._partition_or_warn(event.partition_id)
            if partition is not None:
                partition.secure_arm = event.value

        elif isinstance(event, QolsysEventZoneEventActive):
            if event.zone.status.lower() == 'open':
                state.zone_open(event.zone.id)
            else:
                state.zone_closed(event.zone.id)

        elif isinstance(event, (QolsysEventZoneEventUpdate,
                                QolsysEventZoneEventAdd)):
            # These events provide a full zone object, so we need to provide
            # it our current partition object
            partition = self._partition_or_warn(event.zone.partition_id)
            if partition is None:
                return
            event.zone.partition = partition

            if isinstance(event, QolsysEventZoneEventUpdate):
                state.zone_update(event.zone)
            else:
                state.zone_add(event.zone)

        elif isinstance(event, QolsysEventArming):
            partition = self._partition_or_warn(event.partition_id)
            if partition is not None:
                partition.status = event.arming_type

        elif isinstance(event, QolsysEventAlarm):
            partition = self._partition_or_warn(event.partition_id)
            if partition is not None:
                partition.triggered(alarm_type=event.alarm_type)

        elif isinstance(event, QolsysEventError):
            partition = self._partition_or_warn(event.partition_id)
            if partition is not None:
                partition.errored(error_type=event.error_type,
                                  error_description=event.description)

        else:
            LOGGER.info("Uncaught event %s; ignored", event)

    def _partition_or_warn(self, partition_id) -> Optional[QolsysPartition]:
        partition = self.state.partition(partition_id)
        if partition is None:
            LOGGER.warning("Partition %s not found", partition_id)
        return partition
