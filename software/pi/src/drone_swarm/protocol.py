from __future__ import annotations

import struct

from .models import FlowSample


MAGIC = 0x4F46
VERSION = 1
PACKET = struct.Struct("<HBBIIIiiHHBBH")
PACKET_SIZE = PACKET.size


class FlowPacketError(ValueError):
    pass


def crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (
                crc << 1
            ) & 0xFFFF
    return crc


def decode_packet(data: bytes, received_monotonic: float | None = None) -> FlowSample:
    if len(data) != PACKET_SIZE:
        raise FlowPacketError(f"expected {PACKET_SIZE} bytes, got {len(data)}")
    fields = PACKET.unpack(data)
    (
        magic,
        version,
        sensor_id,
        sequence,
        capture_us,
        dt_us,
        flow_x_q16,
        flow_y_q16,
        width,
        height,
        quality,
        flags,
        received_crc,
    ) = fields
    if magic != MAGIC:
        raise FlowPacketError(f"bad magic 0x{magic:04x}")
    if version != VERSION:
        raise FlowPacketError(f"unsupported version {version}")
    expected_crc = crc16_ccitt(data[:-2])
    if received_crc != expected_crc:
        raise FlowPacketError(
            f"CRC mismatch: received 0x{received_crc:04x}, "
            f"expected 0x{expected_crc:04x}"
        )
    kwargs = {}
    if received_monotonic is not None:
        kwargs["received_monotonic"] = received_monotonic
    return FlowSample(
        sensor_id=sensor_id,
        sequence=sequence,
        capture_us=capture_us,
        dt_us=dt_us,
        flow_x_px_s=flow_x_q16 / 65536.0,
        flow_y_px_s=flow_y_q16 / 65536.0,
        width=width,
        height=height,
        quality=quality,
        flags=flags,
        **kwargs,
    )


def encode_packet(sample: FlowSample) -> bytes:
    prefix = PACKET.pack(
        MAGIC,
        VERSION,
        sample.sensor_id,
        sample.sequence,
        sample.capture_us,
        sample.dt_us,
        round(sample.flow_x_px_s * 65536.0),
        round(sample.flow_y_px_s * 65536.0),
        sample.width,
        sample.height,
        sample.quality,
        sample.flags,
        0,
    )
    return prefix[:-2] + struct.pack("<H", crc16_ccitt(prefix[:-2]))
