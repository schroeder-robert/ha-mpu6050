# MPU-6050 for Home Assistant

Tilt, acceleration and rotation rate from an **MPU-6050** (GY-521 board and
compatible) on the I2C bus of the Home Assistant host, e.g. a Raspberry Pi.
Made for leveling a camper van, but works for any mounting position.

> Status: early release, tested with one sensor in a camper.

## Entities

- **Tilt X / Tilt Y** (°): roll and pitch of the vehicle
- **Acceleration X / Y / Z** (g)
- **Rotation rate X / Y / Z** (°/s, disabled by default)
- **Chip temperature** (diagnostic)
- **Calibrate as level** button

Each update averages 10 samples, values are rounded to the display precision
so that sensor noise does not flood the recorder.

## Mounting and calibration

1. Park on level ground.
2. Press **Calibrate as level**. The integration measures the gravity vector
   and stores roll/pitch offsets, so the current position reads 0° / 0°.

In the options you can additionally map and invert axes (e.g. if the sensor is
rotated by 90° in the vehicle) and set the update interval. Offsets can also
be entered manually.

## Installation

### Marketplace

1. Settings → Marketplace → Add from link → `https://github.com/schroeder-robert/ha-mpu6050` → Add.
2. Install **MPU-6050** and restart Home Assistant.

### Manual

Copy `custom_components/mpu6050` into `config/custom_components` and restart.

### Enable I2C

- Raspberry Pi OS: `sudo raspi-config` → *Interface Options* → *I2C*.
- Home Assistant Container: pass `/dev/i2c-1` into the container (or run it
  privileged with `/dev` mounted).

## Setup

*Settings → Devices & services → Add integration → MPU-6050*, select the I2C
bus and address (0x68, or 0x69 when AD0 is high).

## Development

```bash
pip install pytest
pytest
```
