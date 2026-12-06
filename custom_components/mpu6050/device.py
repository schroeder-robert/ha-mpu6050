"""Blocking I2C access to an MPU-6050 (run in an executor)."""

from __future__ import annotations

from collections.abc import Callable
import logging
import threading
import time
from typing import Protocol

from .protocol import (
    DLPF_44HZ,
    REG_ACCEL_CONFIG,
    REG_ACCEL_XOUT_H,
    REG_CONFIG,
    REG_GYRO_CONFIG,
    REG_PWR_MGMT_1,
    REG_WHO_AM_I,
    SAMPLE_LENGTH,
    Sample,
    average,
    decode_sample,
)

_LOGGER = logging.getLogger(__name__)

# Known WHO_AM_I values of the MPU-6050 and common clones / successors.
KNOWN_IDS = {0x68, 0x70, 0x71, 0x72, 0x73, 0x98}


class Bus(Protocol):
    """The subset of smbus2.SMBus that is used."""

    def read_byte_data(self, i2c_addr: int, register: int) -> int: ...
    def write_byte_data(self, i2c_addr: int, register: int, value: int) -> None: ...
    def read_i2c_block_data(
        self, i2c_addr: int, register: int, length: int
    ) -> list[int]: ...
    def close(self) -> None: ...


def _open_smbus(bus: int) -> Bus:
    from smbus2 import SMBus  # noqa: PLC0415

    return SMBus(bus)


class Mpu6050:
    """MPU-6050 on an I2C bus. Reopens and reinitialises after errors."""

    def __init__(
        self,
        bus: int,
        address: int,
        *,
        open_bus: Callable[[int], Bus] = _open_smbus,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.bus_number = bus
        self.address = address
        self._open_bus = open_bus
        self._sleep = sleep
        self._bus: Bus | None = None
        self._lock = threading.Lock()
        self.chip_id: int | None = None

    def _ensure_open(self) -> Bus:
        if self._bus is None:
            bus = self._open_bus(self.bus_number)
            try:
                self.chip_id = bus.read_byte_data(self.address, REG_WHO_AM_I)
                if self.chip_id not in KNOWN_IDS:
                    _LOGGER.warning(
                        "Unexpected WHO_AM_I 0x%02x at 0x%02x, trying anyway",
                        self.chip_id,
                        self.address,
                    )
                bus.write_byte_data(self.address, REG_PWR_MGMT_1, 0x00)  # wake up
                bus.write_byte_data(self.address, REG_CONFIG, DLPF_44HZ)
                bus.write_byte_data(self.address, REG_GYRO_CONFIG, 0x00)  # +-250 deg/s
                bus.write_byte_data(self.address, REG_ACCEL_CONFIG, 0x00)  # +-2 g
            except OSError:
                bus.close()
                raise
            self._bus = bus
        return self._bus

    def close(self) -> None:
        """Close the bus."""
        with self._lock:
            if self._bus is not None:
                self._bus.close()
                self._bus = None

    def read(self) -> Sample:
        """Read one sample."""
        with self._lock:
            return self._read()

    def _read(self) -> Sample:
        bus = self._ensure_open()
        try:
            data = bus.read_i2c_block_data(
                self.address, REG_ACCEL_XOUT_H, SAMPLE_LENGTH
            )
        except OSError:
            bus.close()
            self._bus = None
            raise
        return decode_sample(bytes(data))

    def read_average(self, count: int, spacing: float) -> Sample:
        """Read ``count`` samples ``spacing`` seconds apart and average them."""
        with self._lock:
            samples = []
            for i in range(count):
                if i:
                    self._sleep(spacing)
                samples.append(self._read())
            return average(samples)
