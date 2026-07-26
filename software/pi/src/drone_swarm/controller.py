from __future__ import annotations

from math import cos, hypot, sin
from pathlib import Path

from .config import ControlConfig, SwarmConfig
from .models import OdometryState, PeerState, VelocityCommand


def _limit_vector(x: float, y: float, maximum: float) -> tuple[float, float]:
    magnitude = hypot(x, y)
    if magnitude <= maximum or magnitude == 0:
        return x, y
    scale = maximum / magnitude
    return x * scale, y * scale


class FormationController:
    def __init__(self, config: ControlConfig) -> None:
        self.config = config

    def calculate(
        self,
        own: OdometryState,
        leader: PeerState,
        neighbors: list[PeerState],
    ) -> VelocityCommand:
        if hypot(own.x_north_m, own.y_east_m) > self.config.geofence_radius_m:
            return VelocityCommand(0.0, 0.0, valid=False, reason="geofence")

        c_yaw = cos(leader.yaw_rad)
        s_yaw = sin(leader.yaw_rad)
        target_north = (
            leader.x_north_m
            + c_yaw * self.config.offset_north_m
            - s_yaw * self.config.offset_east_m
        )
        target_east = (
            leader.y_east_m
            + s_yaw * self.config.offset_north_m
            + c_yaw * self.config.offset_east_m
        )
        error_north = target_north - own.x_north_m
        error_east = target_east - own.y_east_m
        velocity_north = (
            leader.velocity_north_m_s
            + self.config.position_gain * error_north
            + self.config.velocity_gain
            * (leader.velocity_north_m_s - own.velocity_north_m_s)
        )
        velocity_east = (
            leader.velocity_east_m_s
            + self.config.position_gain * error_east
            + self.config.velocity_gain
            * (leader.velocity_east_m_s - own.velocity_east_m_s)
        )

        for neighbor in neighbors:
            delta_north = own.x_north_m - neighbor.x_north_m
            delta_east = own.y_east_m - neighbor.y_east_m
            distance = hypot(delta_north, delta_east)
            if 1e-3 < distance < self.config.minimum_separation_m:
                strength = (
                    self.config.avoidance_gain
                    * (self.config.minimum_separation_m - distance)
                    / self.config.minimum_separation_m
                )
                velocity_north += strength * delta_north / distance
                velocity_east += strength * delta_east / distance

        velocity_north, velocity_east = _limit_vector(
            velocity_north, velocity_east, self.config.maximum_speed_m_s
        )
        return VelocityCommand(
            north_m_s=velocity_north,
            east_m_s=velocity_east,
            valid=True,
            reason="formation",
        )


class SafetyGate:
    ALLOWED_MODES = {"GUIDED", "GUIDED_NOGPS", "OFFBOARD"}

    def __init__(
        self,
        control: ControlConfig,
        swarm: SwarmConfig,
        cli_enabled: bool,
    ) -> None:
        self.control = control
        self.swarm = swarm
        self.cli_enabled = cli_enabled

    def evaluate(
        self,
        own: OdometryState,
        leader: PeerState | None,
        *,
        authenticated_swarm: bool,
        heartbeat_fresh: bool,
        armed: bool,
        flight_mode: str,
    ) -> tuple[bool, str]:
        checks = (
            (self.control.enabled, "control.disabled in config"),
            (self.cli_enabled, "missing --enable-control"),
            (
                Path(self.control.deadman_file).exists(),
                f"deadman file missing: {self.control.deadman_file}",
            ),
            (authenticated_swarm, "swarm HMAC key missing"),
            (heartbeat_fresh, "FC heartbeat stale"),
            (armed, "FC not armed"),
            (flight_mode.upper() in self.ALLOWED_MODES, "FC mode not GUIDED/OFFBOARD"),
            (
                own.quality >= self.control.minimum_odometry_quality,
                "odometry quality low",
            ),
            (leader is not None, "leader stale"),
            (leader is None or leader.authenticated, "leader not authenticated"),
        )
        for passed, reason in checks:
            if not passed:
                return False, reason
        return True, "enabled"
