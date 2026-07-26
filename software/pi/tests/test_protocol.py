import unittest

from drone_swarm.models import FlowSample
from drone_swarm.protocol import (
    PACKET_SIZE,
    FlowPacketError,
    decode_packet,
    encode_packet,
)


class FlowProtocolTest(unittest.TestCase):
    def test_round_trip(self):
        original = FlowSample(
            sensor_id=2,
            sequence=123,
            capture_us=456789,
            dt_us=33333,
            flow_x_px_s=12.5,
            flow_y_px_s=-7.25,
            width=160,
            height=120,
            quality=201,
            flags=1,
        )
        encoded = encode_packet(original)
        self.assertEqual(len(encoded), PACKET_SIZE)
        decoded = decode_packet(encoded)
        self.assertEqual(decoded.sensor_id, original.sensor_id)
        self.assertEqual(decoded.sequence, original.sequence)
        self.assertAlmostEqual(decoded.flow_x_px_s, original.flow_x_px_s)
        self.assertAlmostEqual(decoded.flow_y_px_s, original.flow_y_px_s)
        self.assertTrue(decoded.valid)

    def test_crc_rejects_corruption(self):
        sample = FlowSample(
            sensor_id=1,
            sequence=1,
            capture_us=1,
            dt_us=1,
            flow_x_px_s=1.0,
            flow_y_px_s=2.0,
            width=160,
            height=120,
            quality=100,
            flags=1,
        )
        corrupted = bytearray(encode_packet(sample))
        corrupted[18] ^= 0x80
        with self.assertRaises(FlowPacketError):
            decode_packet(bytes(corrupted))


if __name__ == "__main__":
    unittest.main()
