import unittest

from drone_swarm.config import EstimatorConfig
from drone_swarm.estimator import PlanarOdometryEstimator
from drone_swarm.models import AttitudeSample, DualFlowMeasurement


class EstimatorTest(unittest.TestCase):
    def test_learns_fc_gyro_bias(self):
        config = EstimatorConfig(
            velocity_lpf_alpha=1.0,
            gyro_bias_alpha=0.05,
        )
        estimator = PlanarOdometryEstimator(config)
        attitude = AttitudeSample(
            yaw_rad=0.0,
            yaw_rate_rad_s=0.13,
            altitude_m=1.0,
        )
        for index in range(1, 201):
            measurement = DualFlowMeasurement(
                timestamp=index * 0.05,
                velocity_body_x_m_s=0.0,
                velocity_body_y_m_s=0.0,
                yaw_rate_rad_s=0.10,
                quality=1.0,
                sensor_count=2,
            )
            estimator.update(attitude, measurement)
        self.assertAlmostEqual(
            estimator.state.gyro_z_bias_rad_s, 0.03, places=4
        )
        self.assertAlmostEqual(estimator.state.yaw_rate_rad_s, 0.10, places=4)

    def test_integrates_body_velocity_in_heading_frame(self):
        estimator = PlanarOdometryEstimator(
            EstimatorConfig(velocity_lpf_alpha=1.0)
        )
        attitude = AttitudeSample(yaw_rad=0.0, altitude_m=1.0)
        estimator.update(
            attitude,
            DualFlowMeasurement(0.0, 1.0, 0.0, 0.0, 1.0, 2),
        )
        state = estimator.update(
            attitude,
            DualFlowMeasurement(1.0, 1.0, 0.0, 0.0, 1.0, 2),
        )
        # The estimator deliberately caps a single propagation interval.
        self.assertAlmostEqual(state.x_north_m, 0.15, places=5)
        self.assertAlmostEqual(state.z_down_m, -1.0, places=5)


if __name__ == "__main__":
    unittest.main()
