from __future__ import annotations

from dataclasses import dataclass, field
from math import isfinite
from time import monotonic


@dataclass(slots=True, frozen=True)
class FlowSample:
    sensor_id: int
    sequence: int
    capture_us: int
    dt_us: int
    flow_x_px_s: float
    flow_y_px_s: float
    width: int
    height: int
    quality: int
    flags: int
    received_monotonic: float = field(default_factory=monotonic)

    @property
    def valid(self) -> bool:
        return (
            bool(self.flags & 0x01)
            and self.quality > 0
            and self.dt_us > 0
            and isfinite(self.flow_x_px_s)
            and isfinite(self.flow_y_px_s)
        )


@dataclass(slots=True)
class AttitudeSample:
    roll_rad: float = 0.0
    pitch_rad: float = 0.0
    yaw_rad: float = 0.0
    roll_rate_rad_s: float = 0.0
    pitch_rate_rad_s: float = 0.0
    yaw_rate_rad_s: float = 0.0
    altitude_m: float = 0.0
    received_monotonic: float = 0.0

    @property
    def fresh(self) -> bool:
        return self.received_monotonic > 0 and (
            monotonic() - self.received_monotonic
        ) < 0.5


@dataclass(slots=True, frozen=True)
class DualFlowMeasurement:
    timestamp: float
    velocity_body_x_m_s: float
    velocity_body_y_m_s: float
    yaw_rate_rad_s: float | None
    quality: float
    sensor_count: int
    front_sequence: int = 0
    rear_sequence: int = 0


@dataclass(slots=True)
class OdometryState:
    timestamp: float = 0.0
    x_north_m: float = 0.0
    y_east_m: float = 0.0
    z_down_m: float = 0.0
    velocity_north_m_s: float = 0.0
    velocity_east_m_s: float = 0.0
    velocity_down_m_s: float = 0.0
    velocity_body_x_m_s: float = 0.0
    velocity_body_y_m_s: float = 0.0
    yaw_rad: float = 0.0
    yaw_rate_rad_s: float = 0.0
    gyro_z_bias_rad_s: float = 0.0
    quality: float = 0.0
    reset_counter: int = 0


@dataclass(slots=True, frozen=True)
class VelocityCommand:
    north_m_s: float
    east_m_s: float
    down_m_s: float = 0.0
    yaw_rate_rad_s: float = 0.0
    valid: bool = False
    reason: str = ""


@dataclass(slots=True)
class PeerState:
    node_id: int
    sequence: int
    sent_unix_ms: int
    x_north_m: float
    y_east_m: float
    z_down_m: float
    velocity_north_m_s: float
    velocity_east_m_s: float
    yaw_rad: float
    quality: float
    authenticated: bool = False
    received_monotonic: float = field(default_factory=monotonic)

    def fresh(self, timeout_s: float) -> bool:
        return monotonic() - self.received_monotonic <= timeout_s
