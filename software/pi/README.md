# Raspberry Pi Zero 2 W companion software

## 1. Simulate before touching hardware

On a PC or Pi with Python 3.11+:

```bash
cd software/pi
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m drone_swarm.main \
  --config config/example.toml --simulate --duration 10
```

The simulation includes a `+0.025 rad/s` FC gyro-Z bias. The reported
`bias_z` should converge toward that value while position follows `truth`.

## 2. Prepare Raspberry Pi OS

Use Raspberry Pi OS Lite 64-bit. Enable I2C and a hardware UART, and disable the
Linux serial console on the UART connected to the FC.

```bash
sudo raspi-config
sudo apt update
sudo apt install -y python3-venv python3-pip i2c-tools git
sudo usermod -aG i2c,dialout "$USER"
```

Log out and in after changing groups. With both XIAOs powered:

```bash
i2cdetect -y 1
```

The table should show `42` and `43`. If either is absent, check 5V/GND first,
then SDA/SCL and the front/rear firmware.

## 3. Install without starting autonomous control

From the repository:

```bash
cd software/pi
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -e .
cp config/example.toml config/local.toml
```

Edit `config/local.toml`:

- measure front/rear camera position from the vehicle rotation center;
- enter effective focal lengths after calibration;
- give every aircraft a unique `node_id`;
- set the common `leader_id`;
- leave `control.enabled = false`.

Run:

```bash
.venv/bin/drone-swarm --config config/local.toml
```

For a system installation:

```bash
sudo ./scripts/install.sh
```

The installer deliberately does **not** enable or start the service.

## 4. Camera and motion calibration

Remove all propellers. Use a textured matte floor and steady lighting.

1. Stationary noise:

   ```bash
   .venv/bin/drone-swarm-calibrate \
     --config config/local.toml --seconds 15
   ```

2. Hold the aircraft level at a measured height.
3. Move it exactly forward and right, one direction at a time.
4. Confirm reported body velocity signs. Adjust each camera's `transform`
   matrix if the axes or signs are wrong.
5. Move a measured distance and tune `focal_x_px` / `focal_y_px` until
   integrated distance agrees.
6. Rotate about the vehicle center without translation. Front/rear lateral
   flow should be opposite and estimated yaw rate should match the FC gyro.
7. Measure actual front-to-rear optical-center spacing and update
   `position_x_m`.

The example focal length `120 px` and baseline `180 mm` are placeholders, not
flight-ready calibration.

## 5. Height input

Optical flow needs distance to the floor. The program accepts FC
`DISTANCE_SENSOR` or `RANGEFINDER` MAVLink messages. A barometric altitude is
not an equivalent floor-distance measurement when terrain or takeoff level
changes.

`fixed_test_height_m` exists only for propeller-off bench testing and must be
zero in real flight.

## 6. Kakute H7 Mini / ArduPilot

J5 contains only GND and UART:

- hub `G` → FC GND
- hub `FC_RX` → FC RX
- hub `FC_TX` → FC TX
- never add a 5V wire

Configure that FC serial port for MAVLink 2 at the selected baud. The default
software output is `ODOMETRY`, which ArduPilot documents as the preferred
external-navigation message and requires at least 4 Hz. This service sends it
at up to 20 Hz.

For ExternalNav, current ArduPilot guidance includes `VISO_TYPE=3`,
`EK3_SRC1_POSXY=6`, and optionally `EK3_SRC1_VELXY=6`. Do not copy parameters
blindly: verify them against the exact ArduPilot version and decide separately
whether Z and yaw come from ExternalNav, barometer, rangefinder or compass.
This estimator does not have an absolute yaw observation, so it should not be
advertised as an absolute heading source.

Alternatively, set `send_odometry=false`, `send_optical_flow=true` and use
ArduPilot's MAVLink optical-flow path (`FLOW_TYPE=5`). Do not fuse both paths
until logs prove the measurements and covariances are consistent.

Before FC fusion:

1. log while disarmed;
2. inspect signs, quality, delay and scale;
3. fly only in a manually recoverable mode with the flow source not selected;
4. select it only after logs pass;
5. keep a pilot-controlled fallback mode on the transmitter.

Official references:

- [ArduPilot non-GPS position estimation](https://ardupilot.org/dev/docs/mavlink-nongps-position-estimation.html)
- [ArduPilot optical-flow setup](https://ardupilot.org/copter/docs/common-optical-flow-sensor-setup.html)
- [MAVLink common messages](https://mavlink.io/en/messages/common.html)

## 7. Swarm telemetry and control

All vehicles use the same `swarm_id`, multicast group and port. Each uses a
unique `node_id`. Create a shared secret outside Git:

```bash
openssl rand -hex 32
sudoedit /etc/drone-swarm.env
```

Contents:

```text
DRONE_SWARM_KEY=the_generated_value
```

Peer telemetry works without a key but is marked unauthenticated and can never
enable control. A follower sends FC velocity setpoints only when **all** of
these are true:

1. `control.enabled = true`;
2. process launched with `--enable-control`;
3. deadman file `/run/drone-swarm/ENABLE_CONTROL` exists;
4. HMAC key is present and the leader packet authenticates;
5. FC heartbeat is fresh, vehicle is armed, mode is GUIDED/GUIDED_NOGPS/OFFBOARD;
6. odometry quality and leader freshness pass;
7. geofence and speed limits pass.

Start with telemetry only. Validate packet loss, latency and common-origin
alignment on the floor before enabling the first control gate. Keep all Pi
clocks synchronized (for example with the same local NTP source); authenticated
packets outside `maximum_clock_skew_ms` are rejected to limit replay.

## 8. Absolute-position limitation

This program estimates a local path by integrating velocity. It cannot stop
position drift indefinitely. For a bounded contest-field position, add and
fuse an allowed reference such as:

- floor AprilTags or a known visual map;
- UWB anchors;
- motion capture;
- GPS outdoors where allowed.

`PlanarOdometryEstimator.update_position_anchor()` is the integration point
for a future absolute/relative anchor measurement.
