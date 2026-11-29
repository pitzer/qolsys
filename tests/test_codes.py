import pytest

from custom_components.qolsysgw.qolsys.codes import resolve_panel_code
from custom_components.qolsysgw.qolsys.exceptions import InvalidUserCodeException
from custom_components.qolsysgw.qolsys.exceptions import MissingUserCodeException


def test_panel_code_used_when_configured():
    assert resolve_panel_code(provided='1234', panel_code='9999',
                              code_required=False,
                              panel_code_required=True) == '9999'


def test_invalid_code_rejected():
    with pytest.raises(InvalidUserCodeException):
        resolve_panel_code(provided='0000', panel_code='9999',
                           code_required=True, panel_code_required=True)


def test_ha_code_takes_precedence_over_panel_code():
    assert resolve_panel_code(provided='1111', panel_code='9999',
                              ha_code='1111', code_required=True,
                              panel_code_required=True) == '9999'


def test_provided_code_forwarded_without_panel_code():
    assert resolve_panel_code(provided=1234, code_required=True,
                              panel_code_required=True) == '1234'


def test_missing_code():
    with pytest.raises(MissingUserCodeException):
        resolve_panel_code(panel_code_required=True)


def test_no_panel_code_needed():
    assert resolve_panel_code(panel_code_required=False) is None
