"""Tests for the blocking device wrapper with a fake bus."""

import pytest

from custom_components.mpu6050.device import Mpu6050
from custom_components.mpu6050.protocol import REG_ACCEL_XOUT_H, REG_PWR_MGMT_1

from .test_protocol import raw


class FakeBus:
    def __init__(self, samples, who_am_i=0x68, fail_reads=0):
        self.samples = list(samples)
        self.who_am_i = who_am_i
        self.fail_reads = fail_reads
        self.writes = []
        self.closed = False

    def read_byte_data(self, addr, register):
        return self.who_am_i

    def write_byte_data(self, addr, register, value):
        self.writes.append((register, value))

    def read_i2c_block_data(self, addr, register, length):
        assert register == REG_ACCEL_XOUT_H
        if self.fail_reads:
            self.fail_reads -= 1
            raise OSError(121, "Remote I/O error")
        return list(self.samples.pop(0))

    def close(self):
        self.closed = True


def test_init_and_average() -> None:
    bus = FakeBus([raw(0, 0, 16384, 0, 0, 0, 0), raw(1638, 0, 16384, 340, 131, 0, 0)])
    sleeps = []
    device = Mpu6050(1, 0x68, open_bus=lambda n: bus, sleep=sleeps.append)
    sample = device.read_average(2, 0.05)
    assert (REG_PWR_MGMT_1, 0) in bus.writes
    assert sample.accel == pytest.approx((0.05, 0, 1.0), abs=1e-3)
    assert sample.gyro[0] == pytest.approx(0.5)
    assert sleeps == [0.05]
    assert device.chip_id == 0x68


def test_reopen_after_error() -> None:
    buses = []

    def open_bus(n):
        bus = FakeBus([raw(0, 0, 16384, 0, 0, 0, 0)], fail_reads=1 if not buses else 0)
        buses.append(bus)
        return bus

    device = Mpu6050(1, 0x68, open_bus=open_bus)
    with pytest.raises(OSError):
        device.read()
    assert buses[0].closed
    assert device.read().accel[2] == 1.0
    assert len(buses) == 2


def test_unknown_chip_id_is_tolerated(caplog) -> None:
    bus = FakeBus([raw(0, 0, 16384, 0, 0, 0, 0)], who_am_i=0x12)
    Mpu6050(1, 0x68, open_bus=lambda n: bus).read()
    assert "Unexpected WHO_AM_I" in caplog.text
