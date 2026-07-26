import unittest

from drone_swarm.config import CameraConfig, EstimatorConfig
from drone_swarm.dual_flow import DualFlowFusion
from drone_swarm.models import AttitudeSample, FlowSample


class DualFlowTest(unittest.TestCase):
    def setUp(self):
        self.front = CameraConfig(
            sensor_id=1,
            i2c_address=0x42,
            position_x_m=0.1,
            position_y_m=0.0,
            focal_x_px=100.0,
            focal_y_px=100.0,
            transform=(1.0, 0.0, 0.0, 1.0),
        )
        self.rear = CameraConfig(
            sensor_id=2,
            i2c_address=0x43,
            position_x_m=-0.1,
            position_y_m=0.0,
            focal_x_px=100.0,
            focal_y_px=100.0,
            transform=(1.0, 0.0, 0.0, 1.0),
        )

    @staticmethod
    def sample(sensor_id, sequence, velocity_x, velocity_y):
        return FlowSample(
            sensor_id=sensor_id,
            sequence=sequence,
            capture_us=sequence * 33333,
            dt_us=33333,
            flow_x_px_s=-velocity_x * 100.0,
            flow_y_px_s=-velocity_y * 100.0,
            width=160,
            height=120,
            quality=230,
            flags=1,
        )

    def test_separates_translation_and_yaw(self):
        fusion = DualFlowFusion(self.front, self.rear, EstimatorConfig())
        center_x = 1.0
        center_y = 0.2
        yaw_rate = 0.3
        fusion.ingest(
            [
                self.sample(1, 1, center_x, center_y + yaw_rate * 0.1),
                self.sample(2, 1, center_x, center_y - yaw_rate * 0.1),
            ]
        )
        result = fusion.fuse(AttitudeSample(), height_m=1.0)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result.velocity_body_x_m_s, center_x, places=5)
        self.assertAlmostEqual(result.velocity_body_y_m_s, center_y, places=5)
        self.assertAlmostEqual(result.yaw_rate_rad_s, yaw_rate, places=5)
        self.assertEqual(result.sensor_count, 2)

    def test_one_camera_falls_back_to_fc_yaw_rate(self):
        fusion = DualFlowFusion(self.front, self.rear, EstimatorConfig())
        fusion.ingest([self.sample(1, 1, 0.7, 0.12)])
        attitude = AttitudeSample(yaw_rate_rad_s=0.2)
        result = fusion.fuse(attitude, height_m=1.0)
        self.assertIsNotNone(result)
        self.assertIsNone(result.yaw_rate_rad_s)
        self.assertAlmostEqual(result.velocity_body_y_m_s, 0.1, places=5)


if __name__ == "__main__":
    unittest.main()
