from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class CameraConfig:
    sensor_id: int
    i2c_address: int
    position_x_m: float
    position_y_m: float
    focal_x_px: float
    focal_y_px: float
    transform: tuple[float, float, float, float]


@dataclass(slots=True)
class TransportConfig:
    kind: str = "i2c"
    i2c_bus: int = 1
    front_serial: str = "/dev/ttyAMA2"
    rear_serial: str = "/dev/ttyAMA3"
    serial_baud: int = 921600


@dataclass(slots=True)
class MavlinkConfig:
    endpoint: str = "/dev/serial0"
    baud: int = 921600
    source_system: int = 42
    source_component: int = 191
    send_odometry: bool = True
    send_optical_flow: bool = False
    target_system: int = 1
    target_component: int = 1


@dataclass(slots=True)
class EstimatorConfig:
    minimum_height_m: float = 0.12
    maximum_height_m: float = 5.0
    minimum_quality: int = 35
    maximum_sample_age_s: float = 0.12
    velocity_lpf_alpha: float = 0.35
    gyro_bias_alpha: float = 0.02
    fixed_test_height_m: float = 0.0


@dataclass(slots=True)
class SwarmConfig:
    swarm_id: str = "flight-robot-contest"
    node_id: int = 1
    leader_id: int = 1
    multicast_group: str = "239.42.0.42"
    port: int = 14580
    interface_ip: str = "0.0.0.0"
    transmit_hz: float = 10.0
    peer_timeout_s: float = 0.5
    maximum_clock_skew_ms: int = 2000
    hmac_key_env: str = "DRONE_SWARM_KEY"


@dataclass(slots=True)
class ControlConfig:
    enabled: bool = False
    deadman_file: str = "/run/drone-swarm/ENABLE_CONTROL"
    offset_north_m: float = 0.0
    offset_east_m: float = 0.0
    position_gain: float = 0.7
    velocity_gain: float = 0.2
    maximum_speed_m_s: float = 0.6
    geofence_radius_m: float = 4.0
    minimum_separation_m: float = 0.8
    avoidance_gain: float = 0.5
    minimum_odometry_quality: float = 0.35


@dataclass(slots=True)
class AppConfig:
    loop_hz: float
    front: CameraConfig
    rear: CameraConfig
    transport: TransportConfig = field(default_factory=TransportConfig)
    mavlink: MavlinkConfig = field(default_factory=MavlinkConfig)
    estimator: EstimatorConfig = field(default_factory=EstimatorConfig)
    swarm: SwarmConfig = field(default_factory=SwarmConfig)
    control: ControlConfig = field(default_factory=ControlConfig)


def _camera(data: dict) -> CameraConfig:
    transform = tuple(float(value) for value in data["transform"])
    if len(transform) != 4:
        raise ValueError("camera transform must contain four values")
    return CameraConfig(
        sensor_id=int(data["sensor_id"]),
        i2c_address=int(data["i2c_address"]),
        position_x_m=float(data["position_x_m"]),
        position_y_m=float(data["position_y_m"]),
        focal_x_px=float(data["focal_x_px"]),
        focal_y_px=float(data["focal_y_px"]),
        transform=transform,  # type: ignore[arg-type]
    )


def _load_dataclass(cls, data: dict):
    allowed = cls.__dataclass_fields__.keys()
    return cls(**{key: value for key, value in data.items() if key in allowed})


def load_config(path: str | os.PathLike[str]) -> AppConfig:
    with Path(path).open("rb") as source:
        data = tomllib.load(source)
    front = _camera(data["camera_front"])
    rear = _camera(data["camera_rear"])
    if front.sensor_id == rear.sensor_id:
        raise ValueError("front and rear sensor IDs must differ")
    return AppConfig(
        loop_hz=float(data.get("app", {}).get("loop_hz", 30.0)),
        front=front,
        rear=rear,
        transport=_load_dataclass(TransportConfig, data.get("transport", {})),
        mavlink=_load_dataclass(MavlinkConfig, data.get("mavlink", {})),
        estimator=_load_dataclass(EstimatorConfig, data.get("estimator", {})),
        swarm=_load_dataclass(SwarmConfig, data.get("swarm", {})),
        control=_load_dataclass(ControlConfig, data.get("control", {})),
    )
