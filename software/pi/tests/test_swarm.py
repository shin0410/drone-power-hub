import unittest

from drone_swarm.models import PeerState
from drone_swarm.swarm import PeerRegistry, SwarmCodec, SwarmPacketError


class SwarmCodecTest(unittest.TestCase):
    def setUp(self):
        self.state = PeerState(
            node_id=2,
            sequence=55,
            sent_unix_ms=123456,
            x_north_m=1.2,
            y_east_m=-0.3,
            z_down_m=-1.0,
            velocity_north_m_s=0.1,
            velocity_east_m_s=0.2,
            yaw_rad=0.4,
            quality=0.8,
        )

    def test_authenticated_round_trip(self):
        codec = SwarmCodec("test", b"0123456789abcdef0123456789abcdef")
        decoded = codec.decode(codec.encode(self.state))
        self.assertTrue(decoded.authenticated)
        self.assertEqual(decoded.node_id, self.state.node_id)
        self.assertAlmostEqual(decoded.x_north_m, self.state.x_north_m)

    def test_tampering_is_rejected(self):
        codec = SwarmCodec("test", b"0123456789abcdef0123456789abcdef")
        encoded = codec.encode(self.state)
        tampered = encoded.replace(b'"n":1.2', b'"n":2.2')
        with self.assertRaises(SwarmPacketError):
            codec.decode(tampered)

    def test_unsigned_telemetry_is_marked_unauthenticated(self):
        codec = SwarmCodec("test", None)
        decoded = codec.decode(codec.encode(self.state))
        self.assertFalse(decoded.authenticated)

    def test_registry_rejects_replayed_sequence(self):
        registry = PeerRegistry()
        registry.update(self.state)
        replay = PeerState(
            node_id=self.state.node_id,
            sequence=self.state.sequence - 1,
            sent_unix_ms=self.state.sent_unix_ms,
            x_north_m=99.0,
            y_east_m=0.0,
            z_down_m=0.0,
            velocity_north_m_s=0.0,
            velocity_east_m_s=0.0,
            yaw_rad=0.0,
            quality=1.0,
        )
        registry.update(replay)
        self.assertAlmostEqual(
            registry.peers[self.state.node_id].x_north_m,
            self.state.x_north_m,
        )


if __name__ == "__main__":
    unittest.main()
