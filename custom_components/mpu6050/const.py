"""Constants for the MPU-6050 integration."""

from typing import Final

DOMAIN: Final = "mpu6050"
MANUFACTURER: Final = "TDK InvenSense"
MODEL: Final = "MPU-6050"
DEFAULT_NAME: Final = "MPU-6050"

CONF_BUS: Final = "bus"
CONF_ADDRESS: Final = "address"

CONF_UPDATE_INTERVAL: Final = "update_interval"
CONF_ROLL_OFFSET: Final = "roll_offset"
CONF_PITCH_OFFSET: Final = "pitch_offset"
CONF_YAW_OFFSET: Final = "yaw_offset"
CONF_AXIS: Final = "{}_axis"  # x_axis, y_axis, z_axis
CONF_FLIP: Final = "{}_flip"  # x_flip, y_flip, z_flip

DEFAULT_UPDATE_INTERVAL: Final = 1.0
MIN_UPDATE_INTERVAL: Final = 0.5

# Samples averaged per update and their spacing in seconds.
SAMPLES_PER_UPDATE: Final = 10
MAX_SAMPLE_SPACING: Final = 0.05
# Samples averaged for the level calibration.
CALIBRATION_SAMPLES: Final = 40
CALIBRATION_SPACING: Final = 0.025
