from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from time import monotonic

from .config import CameraConfig, EstimatorConfig
from .models import AttitudeSample, DualFlowMeasurement, FlowSample


@dataclass(slots=True)
class _PlanarObservation:
    sensor_id: int
    sequence: int
    velocity_x: float
    velocity_y: float
    position_x: float
    position_y: float
    weight: float


def _solve_3x3(matrix: list[list[float]], vector: list[float]) -> list[float] | None:
    augmented = [row[:] + [value] for row, value in zip(matrix, vector, strict=True)]
    for column in range(3):
        pivot = max(range(column, 3), key=lambda row: abs(augmented[row][column]))
        if abs(augmented[pivot][column]) < 1e-9:
            return None
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        divisor = augmented[column][column]
        augmented[column] = [value / divisor for value in augmented[column]]
        for row in range(3):
            if row == column:
                continue
            factor = augmented[row][column]
            augmented[row] = [
                value - factor * pivot_value
                for value, pivot_value in zip(
                    augmented[row], augmented[column], strict=True
                )
            ]
    return [augmented[row][3] for row in range(3)]


class DualFlowFusion:
    """Separate planar translation and yaw rate using two displaced cameras.

    Each camera measures the ground-relative velocity at its mounting point:

        v_camera = v_center + omega_z x r_camera

    With front and rear cameras at different X positions, their lateral
    velocity difference observes yaw rate. It does not observe absolute yaw.
    """

    def __init__(
        self,
        front: CameraConfig,
        rear: CameraConfig,
        estimator: EstimatorConfig,
    ) -> None:
        self.cameras = {front.sensor_id: front, rear.sensor_id: rear}
        self.config = estimator
        self.latest: dict[int, FlowSample] = {}
        self.last_fused_sequences: tuple[int, int] = (0, 0)

    def ingest(self, samples: list[FlowSample]) -> None:
        for sample in samples:
            if sample.sensor_id in self.cameras:
                previous = self.latest.get(sample.sensor_id)
                if previous is None or sample.sequence != previous.sequence:
                    self.latest[sample.sensor_id] = sample

    def _observation(
        self,
        sample: FlowSample,
        camera: CameraConfig,
        attitude: AttitudeSample,
        height_m: float,
    ) -> _PlanarObservation | None:
        if not sample.valid or sample.quality < self.config.minimum_quality:
            return None
        if monotonic() - sample.received_monotonic > self.config.maximum_sample_age_s:
            return None
        # First-order compensation of image motion from body roll/pitch rates.
        # Signs and axes are finalized by the configurable 2x2 transform.
        flow_x = (
            sample.flow_x_px_s
            - attitude.pitch_rate_rad_s * camera.focal_x_px
        )
        flow_y = (
            sample.flow_y_px_s
            + attitude.roll_rate_rad_s * camera.focal_y_px
        )
        plane_x = -flow_x * height_m / camera.focal_x_px
        plane_y = -flow_y * height_m / camera.focal_y_px
        m00, m01, m10, m11 = camera.transform
        body_x = m00 * plane_x + m01 * plane_y
        body_y = m10 * plane_x + m11 * plane_y
        if not all(isfinite(value) for value in (body_x, body_y)):
            return None
        return _PlanarObservation(
            sensor_id=sample.sensor_id,
            sequence=sample.sequence,
            velocity_x=body_x,
            velocity_y=body_y,
            position_x=camera.position_x_m,
            position_y=camera.position_y_m,
            weight=max(0.05, sample.quality / 255.0),
        )

    def fuse(
        self,
        attitude: AttitudeSample,
        height_m: float,
        timestamp: float | None = None,
    ) -> DualFlowMeasurement | None:
        if not (self.config.minimum_height_m <= height_m <= self.config.maximum_height_m):
            return None
        observations: list[_PlanarObservation] = []
        for sensor_id, camera in self.cameras.items():
            sample = self.latest.get(sensor_id)
            if sample is not None:
                observation = self._observation(sample, camera, attitude, height_m)
                if observation is not None:
                    observations.append(observation)
        if not observations:
            return None

        sequence_by_sensor = {item.sensor_id: item.sequence for item in observations}
        front_id, rear_id = tuple(self.cameras.keys())
        sequences = (
            sequence_by_sensor.get(front_id, 0),
            sequence_by_sensor.get(rear_id, 0),
        )
        if sequences == self.last_fused_sequences:
            return None

        yaw_rate: float | None = None
        if len(observations) >= 2:
            normal = [[0.0] * 3 for _ in range(3)]
            rhs = [0.0] * 3
            for item in observations:
                rows = (
                    ([1.0, 0.0, -item.position_y], item.velocity_x),
                    ([0.0, 1.0, item.position_x], item.velocity_y),
                )
                for coefficients, measured in rows:
                    for row in range(3):
                        rhs[row] += item.weight * coefficients[row] * measured
                        for column in range(3):
                            normal[row][column] += (
                                item.weight
                                * coefficients[row]
                                * coefficients[column]
                            )
            solution = _solve_3x3(normal, rhs)
            if solution is None:
                return None
            velocity_x, velocity_y, yaw_rate = solution
        else:
            item = observations[0]
            yaw_rate = None
            velocity_x = (
                item.velocity_x + attitude.yaw_rate_rad_s * item.position_y
            )
            velocity_y = (
                item.velocity_y - attitude.yaw_rate_rad_s * item.position_x
            )

        self.last_fused_sequences = sequences
        quality = sum(item.weight for item in observations) / len(observations)
        return DualFlowMeasurement(
            timestamp=monotonic() if timestamp is None else timestamp,
            velocity_body_x_m_s=velocity_x,
            velocity_body_y_m_s=velocity_y,
            yaw_rate_rad_s=yaw_rate,
            quality=quality,
            sensor_count=len(observations),
            front_sequence=sequences[0],
            rear_sequence=sequences[1],
        )
