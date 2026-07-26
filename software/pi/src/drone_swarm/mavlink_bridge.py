from __future__ import annotations

import logging
from math import cos, sin
from time import monotonic_ns

from .config import CameraConfig, MavlinkConfig
from .models import AttitudeSample, FlowSample, OdometryState, VelocityCommand


LOG = logging.getLogger(__name__)


def euler_to_quaternion(
    roll: float, pitch: float, yaw: float
) -> list[float]:
    cr = cos(roll * 0.5)
    sr = sin(roll * 0.5)
    cp = cos(pitch * 0.5)
    sp = sin(pitch * 0.5)
    cy = cos(yaw * 0.5)
    sy = sin(yaw * 0.5)
    return [
        cr * cp * cy + sr * sp * sy,
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
    ]


class MavlinkBridge:
    def __init__(self, config: MavlinkConfig) -> None:
        try:
            from pymavlink import mavutil
        except ImportError as error:
            raise RuntimeError("install pymavlink for FC communication") from error
        self.mavutil = mavutil
        self.config = config
        self.connection = mavutil.mavlink_connection(
            config.endpoint,
            baud=config.baud,
            source_system=config.source_system,
            source_component=config.source_component,
            autoreconnect=True,
        )
        self.attitude = AttitudeSample()
        self.last_heartbeat_monotonic = 0.0
        self.armed = False
        self.mode = ""

    def poll(self, maximum_messages: int = 50) -> AttitudeSample:
        for _ in range(maximum_messages):
            message = self.connection.recv_match(blocking=False)
            if message is None:
                break
            message_type = message.get_type()
            now = monotonic_ns() / 1e9
            if message_type == "ATTITUDE":
                self.attitude.roll_rad = float(message.roll)
                self.attitude.pitch_rad = float(message.pitch)
                self.attitude.yaw_rad = float(message.yaw)
                self.attitude.roll_rate_rad_s = float(message.rollspeed)
                self.attitude.pitch_rate_rad_s = float(message.pitchspeed)
                self.attitude.yaw_rate_rad_s = float(message.yawspeed)
                self.attitude.received_monotonic = now
            elif message_type == "DISTANCE_SENSOR":
                distance_m = float(message.current_distance) * 0.01
                if distance_m > 0:
                    self.attitude.altitude_m = distance_m
            elif message_type == "RANGEFINDER":
                distance_m = float(message.distance)
                if distance_m > 0:
                    self.attitude.altitude_m = distance_m
            elif message_type == "HEARTBEAT":
                self.last_heartbeat_monotonic = now
                self.armed = bool(
                    message.base_mode
                    & self.mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED
                )
                try:
                    self.mode = self.mavutil.mode_string_v10(message)
                except Exception:
                    self.mode = ""
        return self.attitude

    @property
    def heartbeat_fresh(self) -> bool:
        return monotonic_ns() / 1e9 - self.last_heartbeat_monotonic < 1.0

    def send_odometry(
        self, state: OdometryState, attitude: AttitudeSample
    ) -> None:
        if not self.config.send_odometry:
            return
        mavlink = self.mavutil.mavlink
        quaternion = euler_to_quaternion(
            attitude.roll_rad, attitude.pitch_rad, state.yaw_rad
        )
        position_sigma = 0.10 + (1.0 - state.quality) * 2.0
        velocity_sigma = 0.05 + (1.0 - state.quality) * 1.0
        pose_covariance = [0.0] * 21
        velocity_covariance = [0.0] * 21
        pose_covariance[0] = pose_covariance[6] = position_sigma**2
        pose_covariance[11] = 0.25
        pose_covariance[15] = pose_covariance[18] = 0.1
        pose_covariance[20] = 0.2 + abs(state.gyro_z_bias_rad_s)
        velocity_covariance[0] = velocity_covariance[6] = velocity_sigma**2
        velocity_covariance[11] = 0.25
        time_usec = monotonic_ns() // 1000
        self.connection.mav.odometry_send(
            time_usec,
            mavlink.MAV_FRAME_LOCAL_NED,
            mavlink.MAV_FRAME_BODY_FRD,
            state.x_north_m,
            state.y_east_m,
            state.z_down_m,
            quaternion,
            state.velocity_body_x_m_s,
            state.velocity_body_y_m_s,
            state.velocity_down_m_s,
            attitude.roll_rate_rad_s,
            attitude.pitch_rate_rad_s,
            state.yaw_rate_rad_s,
            pose_covariance,
            velocity_covariance,
            state.reset_counter,
            mavlink.MAV_ESTIMATOR_TYPE_VISION,
            round(max(0.0, min(1.0, state.quality)) * 100),
        )

    def send_optical_flow(
        self,
        sample: FlowSample,
        camera: CameraConfig,
        attitude: AttitudeSample,
    ) -> None:
        if not self.config.send_optical_flow or sample.dt_us <= 0:
            return
        integration_seconds = sample.dt_us * 1e-6
        self.connection.mav.optical_flow_rad_send(
            monotonic_ns() // 1000,
            sample.sensor_id,
            sample.dt_us,
            sample.flow_x_px_s / camera.focal_x_px * integration_seconds,
            sample.flow_y_px_s / camera.focal_y_px * integration_seconds,
            attitude.roll_rate_rad_s * integration_seconds,
            attitude.pitch_rate_rad_s * integration_seconds,
            attitude.yaw_rate_rad_s * integration_seconds,
            0,
            sample.quality,
            0,
            attitude.altitude_m if attitude.altitude_m > 0 else -1.0,
        )

    def send_velocity_setpoint(self, command: VelocityCommand) -> None:
        if not command.valid:
            return
        mavlink = self.mavutil.mavlink
        # Ignore position, acceleration and yaw. Use NED velocity + yaw rate.
        type_mask = (
            (1 << 0)
            | (1 << 1)
            | (1 << 2)
            | (1 << 6)
            | (1 << 7)
            | (1 << 8)
            | (1 << 10)
        )
        self.connection.mav.set_position_target_local_ned_send(
            (monotonic_ns() // 1_000_000) & 0xFFFFFFFF,
            self.config.target_system,
            self.config.target_component,
            mavlink.MAV_FRAME_LOCAL_NED,
            type_mask,
            0.0,
            0.0,
            0.0,
            command.north_m_s,
            command.east_m_s,
            command.down_m_s,
            0.0,
            0.0,
            0.0,
            0.0,
            command.yaw_rate_rad_s,
        )

    def close(self) -> None:
        self.connection.close()


class NullMavlinkBridge:
    """Simulation replacement with the same public surface."""

    def __init__(self) -> None:
        self.attitude = AttitudeSample()
        self.armed = False
        self.mode = "SIM"
        self.last_command: VelocityCommand | None = None

    @property
    def heartbeat_fresh(self) -> bool:
        return True

    def poll(self, maximum_messages: int = 50) -> AttitudeSample:
        del maximum_messages
        return self.attitude

    def send_odometry(
        self, state: OdometryState, attitude: AttitudeSample
    ) -> None:
        del state, attitude

    def send_optical_flow(
        self,
        sample: FlowSample,
        camera: CameraConfig,
        attitude: AttitudeSample,
    ) -> None:
        del sample, camera, attitude

    def send_velocity_setpoint(self, command: VelocityCommand) -> None:
        self.last_command = command

    def close(self) -> None:
        pass
