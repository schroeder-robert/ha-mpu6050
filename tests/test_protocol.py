"""Tests for the MPU-6050 math and register decoding."""

import math

import pytest

from custom_components.mpu6050.protocol import (
    Orientation,
    Sample,
    average,
    decode_sample,
    level_offsets,
    process,
    rotate,
    rotation_matrix,
    tilt,
)

# (raw vector, (roll, pitch, yaw) offsets, rotated vector, (roll, pitch))
# computed with calculateRotationMatrix/rotateVector/calculateRotation of the
# original MPU_6050.js under Node.
JS_REFERENCE = [
    (
        (0.02, -0.11, 0.99),
        (0, 50, 0),
        (0.7712397508815191, -0.11, 0.6210388447272944),
        (-10.044203698421882, -50.72434590641151),
    ),
    (
        (0.5, 0.3, 0.8),
        (10, -20, 35),
        (0.05977397818470814, 0.23293444787706835, 0.9602961077314536),
        (13.634624310695312, -3.461672706344709),
    ),
    (
        (-0.2, 0.7, -0.6),
        (0, 0, 90),
        (-0.7, -0.19999999999999996, -0.6),
        (-161.56505117707798, 47.90193788213671),
    ),
]


@pytest.mark.parametrize(("vector", "offsets", "rotated", "angles"), JS_REFERENCE)
def test_matches_js(vector, offsets, rotated, angles) -> None:
    result = rotate(vector, rotation_matrix(*offsets))
    assert result == pytest.approx(rotated, abs=1e-12)
    assert tilt(result) == pytest.approx(angles, abs=1e-9)


def raw(*values: int) -> bytes:
    return b"".join(v.to_bytes(2, "big", signed=True) for v in values)


def test_decode_sample() -> None:
    sample = decode_sample(raw(16384, -8192, 0, -1000, 131, -262, 0))
    assert sample.accel == (1.0, -0.5, 0.0)
    assert sample.gyro == (1.0, -2.0, 0.0)
    assert sample.temperature == pytest.approx(-1000 / 340 + 36.53)


def test_decode_sample_too_short() -> None:
    with pytest.raises(ValueError):
        decode_sample(b"\x00" * 13)


def test_average() -> None:
    a = Sample((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), 20.0)
    b = Sample((0.2, 0.0, 0.9), (3.0, 0.0, 0.0), 22.0)
    avg = average([a, b])
    assert avg.accel == pytest.approx((0.1, 0.0, 0.95))
    assert avg.gyro == pytest.approx((2.0, 0.0, 0.0))
    assert avg.temperature == 21.0
    with pytest.raises(ValueError):
        average([])


def test_level_flat() -> None:
    reading = process(Sample((0.0, 0.0, 1.0), (0.0, 0.0, 0.0), 25.0), Orientation())
    assert reading.tilt_x == pytest.approx(0)
    assert reading.tilt_y == pytest.approx(0)
    assert reading.force == pytest.approx((0, 0, 1))


@pytest.mark.parametrize(
    "accel",
    [(0.02, -0.11, 0.99), (0.77, -0.11, 0.62), (-0.3, 0.5, 0.8), (0.1, 0.95, 0.2)],
)
@pytest.mark.parametrize("yaw", [0.0, 37.0, -90.0])
def test_level_offsets_make_reading_level(accel, yaw) -> None:
    roll, pitch = level_offsets(accel)
    orientation = Orientation(roll_offset=roll, pitch_offset=pitch, yaw_offset=yaw)
    reading = process(Sample(accel, (0.0, 0.0, 0.0), 25.0), orientation)
    assert reading.tilt_x == pytest.approx(0, abs=1e-9)
    assert reading.tilt_y == pytest.approx(0, abs=1e-9)
    assert reading.force[2] == pytest.approx(math.dist((0, 0, 0), accel))


def test_level_offsets_then_tilt_follows_vehicle() -> None:
    mounted = (0.02, -0.11, 0.99)
    roll, pitch = level_offsets(mounted)
    orientation = Orientation(roll_offset=roll, pitch_offset=pitch)
    # Vehicle now tilts 5 deg nose up: rotate the mounted vector accordingly.
    tilted = rotate(rotate(mounted, orientation.matrix), rotation_matrix(0, -5, 0))
    inverse = tuple(zip(*orientation.matrix, strict=True))  # transpose = inverse
    sensor_vector = rotate(tilted, inverse)
    reading = process(Sample(sensor_vector, (0.0, 0.0, 0.0), 25.0), orientation)
    assert reading.tilt_x == pytest.approx(0, abs=1e-9)
    assert abs(reading.tilt_y) == pytest.approx(5)


def test_mapping_and_flip() -> None:
    orientation = Orientation(
        mapping={"x": "y", "y": "x", "z": "z"},
        flip={"x": True, "y": False, "z": False},
    )
    reading = process(Sample((0.1, 0.2, 0.9), (1.0, 2.0, 3.0), 25.0), orientation)
    assert reading.force == pytest.approx((-0.2, 0.1, 0.9))
    assert reading.rotation == pytest.approx((-2.0, 1.0, 3.0))
    assert reading.tilt_x == pytest.approx(math.degrees(math.atan2(0.1, 0.9)))
