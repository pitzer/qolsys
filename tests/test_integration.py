import asyncio
from unittest.mock import patch

import pytest
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.qolsysgw.const import DOMAIN
from custom_components.qolsysgw.qolsys.events import QolsysEvent

SUMMARY = {
    'event': 'INFO',
    'info_type': 'SUMMARY',
    'partition_list': [{
        'partition_id': 0,
        'name': 'Main',
        'status': 'DISARM',
        'secure_arm': False,
        'zone_list': [{
            'id': 'z1', 'type': 'Door_Window', 'name': 'Front Door',
            'group': 'entryexitdelay', 'status': 'Closed', 'state': '0',
            'zone_id': 1, 'zone_type': 1, 'zone_physical_type': 1,
            'zone_alarm_type': 1, 'partition_id': 0,
        }],
    }],
}


class FakeSocket:
    instance = None

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.sent = []
        FakeSocket.instance = self

    async def listen(self):
        await asyncio.Event().wait()

    async def keep_alive(self):
        await asyncio.Event().wait()

    async def send(self, action):
        self.sent.append(action.data)

    async def emit(self, raw):
        await self.kwargs['callback'](QolsysEvent.from_json(raw))


@pytest.fixture
async def setup(hass):
    async def _setup(options=None):
        entry = MockConfigEntry(
            domain=DOMAIN, unique_id='panel',
            data={'host': 'panel', 'port': 12345, 'token': 'tok',
                  'device_name': 'Qolsys Panel'},
            options=options or {},
        )
        entry.add_to_hass(hass)
        with patch('custom_components.qolsysgw.hub.QolsysSocket', FakeSocket):
            assert await hass.config_entries.async_setup(entry.entry_id)
            await hass.async_block_till_done()
        sock = FakeSocket.instance
        await sock.kwargs['connected_callback']()
        await sock.emit(SUMMARY)
        await hass.async_block_till_done()
        return entry, sock
    return _setup


async def test_entities_follow_panel_events(hass, setup):
    entry, sock = await setup()

    alarm = hass.states.get('alarm_control_panel.qolsys_panel_main')
    assert alarm.state == 'disarmed'
    door = hass.states.get('binary_sensor.qolsys_panel_front_door')
    assert door.state == 'off'
    assert door.attributes['device_class'] == 'door'

    await sock.emit({'event': 'ZONE_EVENT', 'zone_event_type': 'ZONE_ACTIVE',
                     'version': 1, 'zone': {'zone_id': 1, 'status': 'Open'}})
    await sock.emit({'event': 'ARMING', 'arming_type': 'ARM_AWAY',
                     'partition_id': 0, 'version': 1})
    await hass.async_block_till_done()
    assert hass.states.get('binary_sensor.qolsys_panel_front_door').state == 'on'
    assert hass.states.get(alarm.entity_id).state == 'armed_away'

    await sock.emit({'event': 'ALARM', 'alarm_type': 'FIRE',
                     'partition_id': 0, 'version': 1})
    await hass.async_block_till_done()
    alarm = hass.states.get(alarm.entity_id)
    assert alarm.state == 'triggered'
    assert alarm.attributes['alarm_type'] == 'FIRE'

    await sock.kwargs['disconnected_callback']()
    await hass.async_block_till_done()
    assert hass.states.get(alarm.entity_id).state == 'unavailable'

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_arm_and_disarm_commands(hass, setup):
    _, sock = await setup({'panel_user_code': '1234',
                           'arm_away_exit_delay': 5})

    await hass.services.async_call(
        'alarm_control_panel', 'alarm_arm_away',
        {'entity_id': 'alarm_control_panel.qolsys_panel_main'}, blocking=True)
    await hass.services.async_call(
        'alarm_control_panel', 'alarm_disarm',
        {'entity_id': 'alarm_control_panel.qolsys_panel_main'}, blocking=True)

    arm, disarm = sock.sent
    assert arm['arming_type'] == 'ARM_AWAY'
    assert arm['delay'] == 5
    assert arm['usercode'] == '1234'
    assert disarm['arming_type'] == 'DISARM'
    assert disarm['usercode'] == '1234'


async def test_disarm_uses_code_from_home_assistant(hass, setup):
    _, sock = await setup()

    await hass.services.async_call(
        'alarm_control_panel', 'alarm_disarm',
        {'entity_id': 'alarm_control_panel.qolsys_panel_main',
         'code': '4321'}, blocking=True)
    assert sock.sent[-1]['usercode'] == '4321'


async def test_wrong_code_is_rejected(hass, setup):
    _, sock = await setup({'panel_user_code': '1234',
                           'code_disarm_required': True})

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            'alarm_control_panel', 'alarm_disarm',
            {'entity_id': 'alarm_control_panel.qolsys_panel_main',
             'code': '0000'}, blocking=True)
    assert sock.sent == []


async def test_trigger_service(hass, setup):
    _, sock = await setup()

    await hass.services.async_call(
        DOMAIN, 'trigger',
        {'entity_id': 'alarm_control_panel.qolsys_panel_main',
         'alarm_type': 'fire'}, blocking=True)
    assert sock.sent[-1]['alarm_type'] == 'FIRE'
