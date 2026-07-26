import tempfile
import unittest
from pathlib import Path

from drone_swarm.config import ControlConfig, SwarmConfig
from drone_swarm.controller import FormationController, SafetyGate
from drone_swarm.models import OdometryState, PeerState


class ControllerTest(unittest.TestCase):
    def test_formation_velocity_points_to_offset(self):
        config = ControlConfig(
            offset_north_m=-1.0,
            offset_east_m=0.5,
            position_gain=1.0,
            velocity_gain=0.0,
            maximum_speed_m_s=2.0,
        )
        controller = FormationController(config)
        own = OdometryState(x_north_m=0.0, y_east_m=0.0)
        leader = PeerState(
            node_id=1,
            sequence=1,
            sent_unix_ms=1,
            x_north_m=2.0,
            y_east_m=1.0,
            z_down_m=-1.0,
            velocity_north_m_s=0.0,
            velocity_east_m_s=0.0,
            yaw_rad=0.0,
            quality=1.0,
            authenticated=True,
        )
        command = controller.calculate(own, leader, [])
        self.assertTrue(command.valid)
        self.assertAlmostEqual(command.north_m_s, 1.0)
        self.assertAlmostEqual(command.east_m_s, 1.5)

    def test_safety_requires_every_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            deadman = Path(directory) / "enable"
            deadman.touch()
            control = ControlConfig(
                enabled=True,
                deadman_file=str(deadman),
                minimum_odometry_quality=0.5,
            )
            gate = SafetyGate(control, SwarmConfig(), cli_enabled=True)
            own = OdometryState(quality=0.9)
            leader = PeerState(
                node_id=1,
                sequence=1,
                sent_unix_ms=1,
                x_north_m=0.0,
                y_east_m=0.0,
                z_down_m=-1.0,
                velocity_north_m_s=0.0,
                velocity_east_m_s=0.0,
                yaw_rad=0.0,
                quality=1.0,
                authenticated=True,
            )
            allowed, _ = gate.evaluate(
                own,
                leader,
                authenticated_swarm=True,
                heartbeat_fresh=True,
                armed=True,
                flight_mode="GUIDED",
            )
            self.assertTrue(allowed)
            denied, reason = gate.evaluate(
                own,
                leader,
                authenticated_swarm=False,
                heartbeat_fresh=True,
                armed=True,
                flight_mode="GUIDED",
            )
            self.assertFalse(denied)
            self.assertIn("HMAC", reason)


if __name__ == "__main__":
    unittest.main()
