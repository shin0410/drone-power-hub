from __future__ import annotations

import argparse
import statistics
import time

from .config import load_config
from .transports import I2CFlowTransport, SerialFlowTransport


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Collect stationary XIAO flow statistics"
    )
    parser.add_argument(
        "--config", default="config/example.toml", help="TOML configuration"
    )
    parser.add_argument("--seconds", type=float, default=10.0)
    args = parser.parse_args()
    config = load_config(args.config)
    if config.transport.kind == "i2c":
        transport = I2CFlowTransport(
            config.transport.i2c_bus,
            (config.front.i2c_address, config.rear.i2c_address),
        )
    elif config.transport.kind == "serial":
        transport = SerialFlowTransport(
            (config.transport.front_serial, config.transport.rear_serial),
            config.transport.serial_baud,
        )
    else:
        raise SystemExit(f"unsupported transport: {config.transport.kind}")

    values: dict[int, list[tuple[float, float, int]]] = {
        config.front.sensor_id: [],
        config.rear.sensor_id: [],
    }
    deadline = time.monotonic() + args.seconds
    try:
        while time.monotonic() < deadline:
            for sample in transport.poll():
                if sample.sensor_id in values and sample.valid:
                    values[sample.sensor_id].append(
                        (
                            sample.flow_x_px_s,
                            sample.flow_y_px_s,
                            sample.quality,
                        )
                    )
            time.sleep(0.01)
    finally:
        transport.close()

    for sensor_id, samples in values.items():
        print(f"sensor {sensor_id}: {len(samples)} valid samples")
        if not samples:
            continue
        x = [sample[0] for sample in samples]
        y = [sample[1] for sample in samples]
        q = [sample[2] for sample in samples]
        print(
            f"  stationary mean flow=({statistics.fmean(x):.2f}, "
            f"{statistics.fmean(y):.2f}) px/s"
        )
        print(
            f"  stdev=({statistics.pstdev(x):.2f}, "
            f"{statistics.pstdev(y):.2f}) px/s, "
            f"quality mean={statistics.fmean(q):.1f}"
        )


if __name__ == "__main__":
    main()
