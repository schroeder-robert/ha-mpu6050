"""MPU-6050 registers and orientation math (pure Python, no I/O).

Processing chain (as in the original connector):

1. raw sample -> acceleration in g, angular rate in deg/s, temperature
2. rotate both vectors with the mounting offsets (yaw -> pitch -> roll)
3. map and flip axes to the vehicle frame
4. tilt angles from the gravity vector
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math

DEFAULT_ADDRESS = 0x68

REG_CONFIG = 0x1A
REG_GYRO_CONFIG = 0x1B
REG_ACCEL_CONFIG = 0x1C
REG_ACCEL_XOUT_H = 0x3B
REG_PWR_MGMT_1 = 0x6B
REG_WHO_AM_I = 0x75

SAMPLE_LENGTH = 14
ACCEL_SCALE = 16384.0  # LSB/g at +-2 g
GYRO_SCALE = 131.0  # LSB/(deg/s) at +-250 deg/s
DLPF_44HZ = 0x03  # digital low pass filter (same as the original connector)

AXES = ("x", "y", "z")

type Vector = tuple[float, float, float]
type Matrix = tuple[Vector, Vector, Vector]


@dataclass(frozen=True, slots=True)
class Sample:
    """One measurement in physical units."""

    accel: Vector
    gyro: Vector
    temperature: float


def _i16(data: bytes, offset: int) -> int:
    return int.from_bytes(data[offset : offset + 2], "big", signed=True)


def decode_sample(data: bytes) -> Sample:
    """Decode the 14 bytes starting at ACCEL_XOUT_H."""
    if len(data) < SAMPLE_LENGTH:
        raise ValueError(f"sample too short: {bytes(data).hex()}")
    accel = tuple(_i16(data, i) / ACCEL_SCALE for i in (0, 2, 4))
    gyro = tuple(_i16(data, i) / GYRO_SCALE for i in (8, 10, 12))
    return Sample(
        accel=accel,  # type: ignore[arg-type]
        gyro=gyro,  # type: ignore[arg-type]
        temperature=_i16(data, 6) / 340 + 36.53,
    )


def average(samples: list[Sample]) -> Sample:
    """Average several samples (noise reduction instead of a Kalman filter)."""
    if not samples:
        raise ValueError("no samples")
    n = len(samples)

    def mean(vectors: list[Vector]) -> Vector:
        return tuple(sum(v[i] for v in vectors) / n for i in range(3))  # type: ignore[return-value]

    return Sample(
        accel=mean([s.accel for s in samples]),
        gyro=mean([s.gyro for s in samples]),
        temperature=sum(s.temperature for s in samples) / n,
    )


def rotation_matrix(roll_deg: float, pitch_deg: float, yaw_deg: float) -> Matrix:
    """Combined rotation matrix, order yaw -> pitch -> roll (Rz * Ry * Rx)."""
    r, p, y = (math.radians(a) for a in (roll_deg, pitch_deg, yaw_deg))
    cr, sr = math.cos(r), math.sin(r)
    cp, sp = math.cos(p), math.sin(p)
    cy, sy = math.cos(y), math.sin(y)
    return (
        (cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy),
        (cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy),
        (-sp, sr * cp, cr * cp),
    )


def rotate(v: Vector, m: Matrix) -> Vector:
    """Multiply ``m`` with ``v``."""
    return tuple(row[0] * v[0] + row[1] * v[1] + row[2] * v[2] for row in m)  # type: ignore[return-value]


def tilt(accel: Vector) -> tuple[float, float]:
    """Return (roll, pitch) in degrees from a gravity vector."""
    x, y, z = accel
    roll = math.degrees(math.atan2(y, z))
    pitch = math.degrees(math.atan2(-x, math.sqrt(y * y + z * z)))
    return roll, pitch


def level_offsets(accel: Vector) -> tuple[float, float]:
    """Roll/pitch offsets that make the current raw ``accel`` read as level.

    With these offsets (and any yaw) the rotated gravity vector points along
    +z, so both tilt angles become 0.
    """
    return tilt(accel)


@dataclass(frozen=True, slots=True)
class Orientation:
    """Mounting of the sensor in the vehicle."""

    roll_offset: float = 0.0
    pitch_offset: float = 0.0
    yaw_offset: float = 0.0
    # Vehicle axis -> sensor axis after rotation, e.g. {"x": "y", ...}
    mapping: dict[str, str] = field(default_factory=lambda: {a: a for a in AXES})
    flip: dict[str, bool] = field(default_factory=lambda: dict.fromkeys(AXES, False))

    @property
    def matrix(self) -> Matrix:
        """Rotation matrix of the offsets."""
        return rotation_matrix(self.roll_offset, self.pitch_offset, self.yaw_offset)

    def to_vehicle(self, v: Vector, matrix: Matrix | None = None) -> Vector:
        """Rotate, map and flip a sensor vector into the vehicle frame."""
        rotated = dict(zip(AXES, rotate(v, matrix or self.matrix), strict=True))
        return tuple(  # type: ignore[return-value]
            rotated[self.mapping[axis]] * (-1 if self.flip[axis] else 1)
            for axis in AXES
        )


@dataclass(frozen=True, slots=True)
class Reading:
    """Values in the vehicle frame."""

    tilt_x: float
    tilt_y: float
    force: Vector
    rotation: Vector
    temperature: float


def process(sample: Sample, orientation: Orientation) -> Reading:
    """Turn a (averaged) sample into vehicle values."""
    matrix = orientation.matrix
    accel = orientation.to_vehicle(sample.accel, matrix)
    gyro = orientation.to_vehicle(sample.gyro, matrix)
    roll, pitch = tilt(accel)
    return Reading(
        tilt_x=roll,
        tilt_y=pitch,
        force=accel,
        rotation=gyro,
        temperature=sample.temperature,
    )
