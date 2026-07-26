from __future__ import annotations

from math import cos, sin
from time import monotonic

from .config import CameraConfig
from .models import AttitudeSample, FlowSample


def _invert_2x2(
    matrix: tuple[float, float, float, float], x: float, y: float
) -> tuple[float, float]:
    m00, m01, m10, m11 = matrix
    determinant = m00 * m11 - m01 * m10
    if abs(determinant) < 1e-9:
        raise ValueError("camera transform is singular")
    return (
        (m11 * x - m01 * y) / determinant,
        (-m10 * x + m00 * y) / determinant,
    )


class OpticalFlowSimulator:
    def __init__(self, front: CameraConfig, rear: CameraConfig) -> None:
        self.cameras = (front, rear)
        self.sequence = {front.sensor_id: 0, rear.sensor_id: 0}
        self.start = monotonic()
        self.last = self.start
        self.true_north = 0.0
        self.true_east = 0.0
        self.true_yaw = 0.0

    def step(self) -> tuple[list[FlowSample], AttitudeSample, dict[str, float]]:
        now = monotonic()
        dt = max(0.001, min(0.1, now - self.last))
        self.last = now
        elapsed = now - self.start
        velocity_body_x = 0.35 + 0.08 * sin(elapsed * 0.7)
        velocity_body_y = 0.12 * sin(elapsed * 0.4)
        yaw_rate = 0.22 * sin(elapsed * 0.55)
        height = 1.2
        self.true_yaw += yaw_rate * dt
        self.true_north += (
            cos(self.true_yaw) * velocity_body_x
            - sin(self.true_yaw) * velocity_body_y
        ) * dt
        self.true_east += (
            sin(self.true_yaw) * velocity_body_x
            + cos(self.true_yaw) * velocity_body_y
        ) * dt

        samples: list[FlowSample] = []
        for camera in self.cameras:
            camera_velocity_x = (
                velocity_body_x - yaw_rate * camera.position_y_m
            )
            camera_velocity_y = (
                velocity_body_y + yaw_rate * camera.position_x_m
            )
            plane_x, plane_y = _invert_2x2(
                camera.transform, camera_velocity_x, camera_velocity_y
            )
            flow_x = -plane_x * camera.focal_x_px / height
            flow_y = -plane_y * camera.focal_y_px / height
            self.sequence[camera.sensor_id] += 1
            samples.append(
                FlowSample(
                    sensor_id=camera.sensor_id,
                    sequence=self.sequence[camera.sensor_id],
                    capture_us=int(elapsed * 1_000_000) & 0xFFFFFFFF,
                    dt_us=round(dt * 1_000_000),
                    flow_x_px_s=flow_x,
                    flow_y_px_s=flow_y,
                    width=160,
                    height=120,
                    quality=220,
                    flags=1,
                    received_monotonic=now,
                )
            )
        attitude = AttitudeSample(
            yaw_rad=self.true_yaw,
            yaw_rate_rad_s=yaw_rate + 0.025,  # simulated gyro Z bias
            altitude_m=height,
            received_monotonic=now,
        )
        truth = {
            "north": self.true_north,
            "east": self.true_east,
            "yaw": self.true_yaw,
            "vx_body": velocity_body_x,
            "vy_body": velocity_body_y,
            "yaw_rate": yaw_rate,
        }
        return samples, attitude, truth
