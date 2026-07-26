from __future__ import annotations

from math import atan2, cos, sin

from .config import EstimatorConfig
from .models import AttitudeSample, DualFlowMeasurement, OdometryState


def wrap_pi(angle: float) -> float:
    return atan2(sin(angle), cos(angle))


class PlanarOdometryEstimator:
    """Short-term dead-reckoning estimator.

    The FC supplies roll, pitch, initial yaw and body rates. Dual optical flow
    supplies body-frame planar velocity and an independent yaw-rate estimate.
    No absolute position or heading is created here; both can still drift.
    """

    def __init__(self, config: EstimatorConfig) -> None:
        self.config = config
        self.state = OdometryState()
        self.initialized = False
        self._last_update = 0.0

    def reset(
        self,
        timestamp: float,
        yaw_rad: float,
        x_north_m: float = 0.0,
        y_east_m: float = 0.0,
    ) -> None:
        self.state = OdometryState(
            timestamp=timestamp,
            x_north_m=x_north_m,
            y_east_m=y_east_m,
            yaw_rad=wrap_pi(yaw_rad),
            reset_counter=(self.state.reset_counter + 1) & 0xFF,
        )
        self._last_update = timestamp
        self.initialized = True

    def update(
        self,
        attitude: AttitudeSample,
        measurement: DualFlowMeasurement,
    ) -> OdometryState:
        if not self.initialized:
            self.reset(measurement.timestamp, attitude.yaw_rad)
        dt = max(0.0, min(0.15, measurement.timestamp - self._last_update))
        self._last_update = measurement.timestamp

        if measurement.yaw_rate_rad_s is not None:
            error = attitude.yaw_rate_rad_s - measurement.yaw_rate_rad_s
            alpha = self.config.gyro_bias_alpha * measurement.quality
            self.state.gyro_z_bias_rad_s += alpha * (
                error - self.state.gyro_z_bias_rad_s
            )
            corrected_gyro = (
                attitude.yaw_rate_rad_s - self.state.gyro_z_bias_rad_s
            )
            blend = min(0.85, measurement.quality)
            yaw_rate = (
                corrected_gyro * (1.0 - blend)
                + measurement.yaw_rate_rad_s * blend
            )
        else:
            yaw_rate = attitude.yaw_rate_rad_s - self.state.gyro_z_bias_rad_s

        self.state.yaw_rate_rad_s = yaw_rate
        self.state.yaw_rad = wrap_pi(self.state.yaw_rad + yaw_rate * dt)

        alpha_v = min(
            1.0,
            max(0.01, self.config.velocity_lpf_alpha * measurement.quality),
        )
        self.state.velocity_body_x_m_s += alpha_v * (
            measurement.velocity_body_x_m_s
            - self.state.velocity_body_x_m_s
        )
        self.state.velocity_body_y_m_s += alpha_v * (
            measurement.velocity_body_y_m_s
            - self.state.velocity_body_y_m_s
        )

        c_yaw = cos(self.state.yaw_rad)
        s_yaw = sin(self.state.yaw_rad)
        north_velocity = (
            c_yaw * self.state.velocity_body_x_m_s
            - s_yaw * self.state.velocity_body_y_m_s
        )
        east_velocity = (
            s_yaw * self.state.velocity_body_x_m_s
            + c_yaw * self.state.velocity_body_y_m_s
        )
        self.state.velocity_north_m_s = north_velocity
        self.state.velocity_east_m_s = east_velocity
        self.state.x_north_m += north_velocity * dt
        self.state.y_east_m += east_velocity * dt
        self.state.z_down_m = -max(0.0, attitude.altitude_m)
        self.state.timestamp = measurement.timestamp
        self.state.quality = measurement.quality
        return self.state

    def update_position_anchor(
        self,
        north_m: float,
        east_m: float,
        standard_deviation_m: float,
    ) -> None:
        """Fuse an optional external position anchor with a bounded gain."""
        variance = max(0.01, standard_deviation_m**2)
        gain = min(0.8, max(0.02, 0.1 / variance))
        self.state.x_north_m += gain * (north_m - self.state.x_north_m)
        self.state.y_east_m += gain * (east_m - self.state.y_east_m)
