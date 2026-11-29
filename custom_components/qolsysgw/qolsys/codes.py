from .exceptions import InvalidUserCodeException
from .exceptions import MissingUserCodeException


def resolve_panel_code(provided: str = None, panel_code: str = None,
                       ha_code: str = None, code_required: bool = False,
                       panel_code_required: bool = False) -> str:
    """
    Validates the code provided by the user (if any) and returns the code that
    has to be sent to the panel for the action.

    - provided: the code typed by the user in Home Assistant
    - panel_code: the code configured to talk to the panel
    - ha_code: a code configured to be asked in Home Assistant, if different
      from the panel code
    - code_required: whether the user has to provide a valid code
    - panel_code_required: whether the panel needs a code to perform the action
    """
    if provided is not None:
        provided = str(provided)

    valid_code = ha_code or panel_code
    # Without any known code, the only thing we can do is to forward
    # what the user typed to the panel, which will validate it itself
    if code_required and valid_code and provided != valid_code:
        raise InvalidUserCodeException(
            'Code received in the control command invalid')

    if not panel_code_required:
        return panel_code

    if panel_code:
        return panel_code

    if provided:
        return provided

    raise MissingUserCodeException(
        'Cannot perform action without a configured panel code')
