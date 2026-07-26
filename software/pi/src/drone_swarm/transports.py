from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections import deque
from time import monotonic

from .models import FlowSample
from .protocol import MAGIC, PACKET_SIZE, FlowPacketError, decode_packet


LOG = logging.getLogger(__name__)
MAGIC_BYTES = MAGIC.to_bytes(2, "little")


class FlowTransport(ABC):
    @abstractmethod
    def poll(self) -> list[FlowSample]:
        raise NotImplementedError

    def close(self) -> None:
        pass


class I2CFlowTransport(FlowTransport):
    def __init__(self, bus: int, addresses: tuple[int, int]):
        try:
            from smbus2 import SMBus, i2c_msg
        except ImportError as error:
            raise RuntimeError("install smbus2 for I2C transport") from error
        self._bus = SMBus(bus)
        self._i2c_msg = i2c_msg
        self._addresses = addresses

    def poll(self) -> list[FlowSample]:
        samples: list[FlowSample] = []
        received = monotonic()
        for address in self._addresses:
            try:
                message = self._i2c_msg.read(address, PACKET_SIZE)
                self._bus.i2c_rdwr(message)
                samples.append(decode_packet(bytes(message), received))
            except (OSError, FlowPacketError) as error:
                LOG.debug("I2C flow read 0x%02x failed: %s", address, error)
        return samples

    def close(self) -> None:
        self._bus.close()


class _SerialPacketParser:
    def __init__(self) -> None:
        self.buffer = bytearray()

    def feed(self, data: bytes, now: float | None = None) -> list[FlowSample]:
        self.buffer.extend(data)
        samples: list[FlowSample] = []
        received = monotonic() if now is None else now
        while len(self.buffer) >= PACKET_SIZE:
            start = self.buffer.find(MAGIC_BYTES)
            if start < 0:
                del self.buffer[:-1]
                break
            if start:
                del self.buffer[:start]
            if len(self.buffer) < PACKET_SIZE:
                break
            candidate = bytes(self.buffer[:PACKET_SIZE])
            try:
                samples.append(decode_packet(candidate, received))
                del self.buffer[:PACKET_SIZE]
            except FlowPacketError:
                del self.buffer[0]
        return samples


class SerialFlowTransport(FlowTransport):
    def __init__(self, ports: tuple[str, str], baud: int):
        try:
            import serial
        except ImportError as error:
            raise RuntimeError("install pyserial for UART transport") from error
        self._ports = [serial.Serial(port, baud, timeout=0) for port in ports]
        self._parsers = [_SerialPacketParser(), _SerialPacketParser()]

    def poll(self) -> list[FlowSample]:
        samples: list[FlowSample] = []
        now = monotonic()
        for port, parser in zip(self._ports, self._parsers, strict=True):
            waiting = port.in_waiting
            if waiting:
                samples.extend(parser.feed(port.read(waiting), now))
        return samples

    def close(self) -> None:
        for port in self._ports:
            port.close()


class QueueFlowTransport(FlowTransport):
    """Deterministic transport used by simulation and tests."""

    def __init__(self) -> None:
        self.queue: deque[FlowSample] = deque()

    def push(self, *samples: FlowSample) -> None:
        self.queue.extend(samples)

    def poll(self) -> list[FlowSample]:
        samples = list(self.queue)
        self.queue.clear()
        return samples
