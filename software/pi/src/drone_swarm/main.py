from __future__ import annotations

import argparse
import logging
import signal
import time
from pathlib import Path

from .config import AppConfig, load_config
from .controller import FormationController, SafetyGate
from .dual_flow import DualFlowFusion
from .estimator import PlanarOdometryEstimator
from .mavlink_bridge import MavlinkBridge, NullMavlinkBridge
from .models import VelocityCommand
from .simulator import OpticalFlowSimulator
from .swarm import NullSwarmLink, SwarmLink
from .transports import I2CFlowTransport, SerialFlowTransport


LOG = logging.getLogger("drone_swarm")


def _real_transport(config: AppConfig):
    if config.transport.kind == "i2c":
        return I2CFlowTransport(
            config.transport.i2c_bus,
            (config.front.i2c_address, config.rear.i2c_address),
        )
    if config.transport.kind == "serial":
        return SerialFlowTransport(
            (config.transport.front_serial, config.transport.rear_serial),
            config.transport.serial_baud,
        )
    raise ValueError(f"unsupported transport {config.transport.kind!r}")


def run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    fusion = DualFlowFusion(config.front, config.rear, config.estimator)
    estimator = PlanarOdometryEstimator(config.estimator)
    controller = FormationController(config.control)
    safety = SafetyGate(config.control, config.swarm, args.enable_control)
    simulation = OpticalFlowSimulator(config.front, config.rear) if args.simulate else None

    if simulation is not None:
        transport = None
        bridge = NullMavlinkBridge()
        swarm = NullSwarmLink(config.swarm)
    else:
        transport = _real_transport(config)
        bridge = MavlinkBridge(config.mavlink)
        swarm = SwarmLink(config.swarm)

    stop = False

    def request_stop(_signum, _frame):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    period = 1.0 / config.loop_hz
    next_iteration = time.monotonic()
    last_broadcast = 0.0
    last_odometry_send = 0.0
    last_status = 0.0
    control_active = False
    started = time.monotonic()
    truth: dict[str, float] | None = None

    try:
        while not stop:
            now = time.monotonic()
            if args.duration > 0 and now - started >= args.duration:
                break
            if simulation is not None:
                samples, attitude, truth = simulation.step()
                bridge.attitude = attitude
            else:
                attitude = bridge.poll()
                samples = transport.poll()

            fusion.ingest(samples)
            for sample in samples:
                camera = (
                    config.front
                    if sample.sensor_id == config.front.sensor_id
                    else config.rear
                )
                bridge.send_optical_flow(sample, camera, attitude)

            height_m = attitude.altitude_m
            if config.estimator.fixed_test_height_m > 0:
                height_m = config.estimator.fixed_test_height_m
                attitude.altitude_m = height_m
            measurement = fusion.fuse(attitude, height_m, now)
            if measurement is not None:
                state = estimator.update(attitude, measurement)
            else:
                state = estimator.state
                state.quality *= 0.98

            if estimator.initialized and now - last_odometry_send >= 0.05:
                bridge.send_odometry(state, attitude)
                last_odometry_send = now

            swarm.receive()
            if (
                estimator.initialized
                and now - last_broadcast >= 1.0 / config.swarm.transmit_hz
            ):
                swarm.transmit(state)
                last_broadcast = now

            if (
                config.swarm.node_id != config.swarm.leader_id
                and estimator.initialized
            ):
                leader = swarm.registry.get(
                    config.swarm.leader_id, config.swarm.peer_timeout_s
                )
                allowed, reason = safety.evaluate(
                    state,
                    leader,
                    authenticated_swarm=swarm.authenticated,
                    heartbeat_fresh=bridge.heartbeat_fresh,
                    armed=bridge.armed,
                    flight_mode=bridge.mode,
                )
                if allowed and leader is not None:
                    command = controller.calculate(
                        state,
                        leader,
                        swarm.registry.fresh(config.swarm.peer_timeout_s),
                    )
                    if command.valid:
                        bridge.send_velocity_setpoint(command)
                        control_active = True
                elif control_active:
                    bridge.send_velocity_setpoint(
                        VelocityCommand(
                            0.0,
                            0.0,
                            valid=True,
                            reason=f"safety stop: {reason}",
                        )
                    )
                    control_active = False

            if now - last_status >= 1.0:
                message = (
                    f"pos=({state.x_north_m:+.2f},{state.y_east_m:+.2f})m "
                    f"vel=({state.velocity_north_m_s:+.2f},"
                    f"{state.velocity_east_m_s:+.2f})m/s "
                    f"yaw={state.yaw_rad:+.2f} q={state.quality:.2f} "
                    f"bias_z={state.gyro_z_bias_rad_s:+.4f}"
                )
                if truth is not None:
                    message += (
                        f" truth=({truth['north']:+.2f},"
                        f"{truth['east']:+.2f})"
                    )
                LOG.info(message)
                last_status = now

            next_iteration += period
            sleep_time = next_iteration - time.monotonic()
            if sleep_time > 0:
                time.sleep(sleep_time)
            else:
                next_iteration = time.monotonic()
    finally:
        if control_active:
            bridge.send_velocity_setpoint(
                VelocityCommand(0.0, 0.0, valid=True, reason="shutdown")
            )
        if transport is not None:
            transport.close()
        bridge.close()
        swarm.close()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Dual-flow odometry and guarded swarm coordinator"
    )
    parser.add_argument(
        "--config",
        default=str(
            Path(__file__).resolve().parents[2] / "config" / "example.toml"
        ),
    )
    parser.add_argument(
        "--simulate", action="store_true", help="run without hardware"
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=0.0,
        help="stop after N seconds; 0 means run forever",
    )
    parser.add_argument(
        "--enable-control",
        action="store_true",
        help="one of several required gates for FC setpoint output",
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        raise SystemExit(run(args))
    except (OSError, RuntimeError, ValueError) as error:
        LOG.error("%s", error)
        raise SystemExit(2) from error


if __name__ == "__main__":
    main()
