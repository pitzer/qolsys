"""Constants for the Qolsys Gateway integration."""

DOMAIN = "qolsysgw"

DEFAULT_PORT = 12345
DEFAULT_DEVICE_NAME = "Qolsys Panel"

CONF_PANEL_HOST = "host"
CONF_PANEL_PORT = "port"
CONF_PANEL_TOKEN = "token"
CONF_DEVICE_NAME = "device_name"

CONF_PANEL_USER_CODE = "panel_user_code"
CONF_HA_USER_CODE = "ha_user_code"
CONF_CODE_ARM_REQUIRED = "code_arm_required"
CONF_CODE_DISARM_REQUIRED = "code_disarm_required"
CONF_CODE_TRIGGER_REQUIRED = "code_trigger_required"
CONF_DEFAULT_TRIGGER_COMMAND = "default_trigger_command"
CONF_ARM_AWAY_EXIT_DELAY = "arm_away_exit_delay"
CONF_ARM_STAY_EXIT_DELAY = "arm_stay_exit_delay"
CONF_ARM_AWAY_BYPASS = "arm_away_bypass"
CONF_ARM_STAY_BYPASS = "arm_stay_bypass"
CONF_DEFAULT_SENSOR_DEVICE_CLASS = "default_sensor_device_class"
CONF_ENABLE_STATIC_SENSORS = "enable_static_sensors_by_default"

TRIGGER_COMMANDS = ["TRIGGER", "TRIGGER_AUXILIARY", "TRIGGER_FIRE", "TRIGGER_POLICE"]

SERVICE_TRIGGER = "trigger"
ATTR_ALARM_TYPE = "alarm_type"
ALARM_TYPES = ["police", "fire", "auxiliary"]

DEFAULT_OPTIONS = {
    CONF_PANEL_USER_CODE: None,
    CONF_HA_USER_CODE: None,
    CONF_CODE_ARM_REQUIRED: False,
    CONF_CODE_DISARM_REQUIRED: False,
    CONF_CODE_TRIGGER_REQUIRED: False,
    CONF_DEFAULT_TRIGGER_COMMAND: "TRIGGER",
    CONF_ARM_AWAY_EXIT_DELAY: None,
    CONF_ARM_STAY_EXIT_DELAY: None,
    CONF_ARM_AWAY_BYPASS: None,
    CONF_ARM_STAY_BYPASS: None,
    CONF_DEFAULT_SENSOR_DEVICE_CLASS: "safety",
    CONF_ENABLE_STATIC_SENSORS: False,
}
