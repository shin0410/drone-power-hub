# Optical-flow odometry and swarm software

This directory contains the software paired with `drone_power_hub A3`.

```text
XIAO FRONT camera ─┐
                   ├─ I2C/UART flow packets ─> Raspberry Pi Zero 2 W
XIAO REAR camera ──┘                              │
                                                  ├─ dual-flow odometry
Kakute H7 attitude + rangefinder ── MAVLink ──────┤
                                                  ├─ MAVLink ODOMETRY -> FC
                                                  └─ authenticated UDP -> peers
```

## What is implemented

- XIAO ESP32S3 Sense:
  - OV2640/OV3660 grayscale capture through Espressif `esp32-camera`
  - textured-tile block matching at 160×120
  - quality, saturation and CRC reporting
  - front/rear builds with distinct IDs and I2C addresses
  - simultaneous I2C and UART output
- Raspberry Pi Zero 2 W:
  - CRC-checked I2C/UART packet readers
  - two-camera least-squares separation of translation and yaw rate
  - FC roll/pitch-rate compensation and Z-gyro bias estimation
  - short-term local NED odometry
  - MAVLink `ODOMETRY` and optional `OPTICAL_FLOW_RAD`
  - HMAC-authenticated multicast peer state
  - leader-relative formation velocity with separation and geofence limits
  - control disabled by default and guarded by independent safety conditions
- Tests:
  - native C++ image-shift recovery
  - Python protocol, fusion, estimator, authentication, formation and config tests
  - hardware-free end-to-end simulation

## Important limitation

Two downward cameras measure planar velocity and yaw **rate**. They do not
measure absolute heading or absolute world position. The resulting local
position is dead reckoning and accumulates error. Long-duration bounded
position requires at least one external reference such as UWB, AprilTags,
motion capture, mapped visual features or GPS where the rules allow it.

The swarm controller assumes every aircraft was initialized in the same NED
origin and heading. It is not a substitute for collision-certified flight
control. Formation setpoint output remains off until explicitly enabled.

## Start here

1. Flash [`xiao_optical_flow`](xiao_optical_flow/README.md) as `front` and
   `rear`.
2. Follow [`pi/README.md`](pi/README.md) to install and simulate the Pi service.
3. Keep propellers removed while calibrating camera axes, focal length, height
   and MAVLink.
4. Validate one aircraft before enabling peer networking.
5. Validate peer telemetry before enabling any FC setpoint output.

Protocol details are in [`protocol/flow_packet.md`](protocol/flow_packet.md).

## Upstream references

- [Seeed XIAO ESP32S3 Sense hardware/pin map](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/)
- [Espressif esp32-camera](https://github.com/espressif/esp32-camera)
- [MAVLink ODOMETRY and OPTICAL_FLOW_RAD](https://mavlink.io/en/messages/common.html)
- [ArduPilot non-GPS position estimation](https://ardupilot.org/dev/docs/mavlink-nongps-position-estimation.html)
- [ArduPilot optical-flow setup and flight-test sequence](https://ardupilot.org/copter/docs/common-optical-flow-sensor-setup.html)
