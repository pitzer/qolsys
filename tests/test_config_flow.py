from unittest.mock import AsyncMock, patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType

from custom_components.qolsysgw.const import DOMAIN

USER_INPUT = {'host': 'panel', 'port': 12345, 'token': 'tok',
              'device_name': 'Qolsys Panel'}


async def test_user_flow_creates_entry(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={'source': config_entries.SOURCE_USER})
    assert result['type'] == FlowResultType.FORM

    with patch('custom_components.qolsysgw.config_flow.check_connection',
               AsyncMock()), \
            patch('custom_components.qolsysgw.async_setup_entry',
                  return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result['flow_id'], USER_INPUT)

    assert result['type'] == FlowResultType.CREATE_ENTRY
    assert result['data'] == USER_INPUT


async def test_user_flow_connection_error(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={'source': config_entries.SOURCE_USER})

    with patch('custom_components.qolsysgw.config_flow.check_connection',
               AsyncMock(side_effect=OSError)):
        result = await hass.config_entries.flow.async_configure(
            result['flow_id'], USER_INPUT)

    assert result['type'] == FlowResultType.FORM
    assert result['errors'] == {'base': 'cannot_connect'}


async def test_options_flow(hass):
    from pytest_homeassistant_custom_component.common import MockConfigEntry

    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT)
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result['type'] == FlowResultType.FORM

    result = await hass.config_entries.options.async_configure(
        result['flow_id'],
        {'panel_user_code': '1234', 'code_arm_required': False,
         'code_disarm_required': False, 'code_trigger_required': False,
         'default_trigger_command': 'TRIGGER_FIRE',
         'arm_away_bypass': False, 'arm_stay_bypass': False,
         'default_sensor_device_class': 'safety',
         'enable_static_sensors_by_default': False})
    assert result['type'] == FlowResultType.CREATE_ENTRY
    assert entry.options['panel_user_code'] == '1234'
