# Validation status

## Automated checks completed

- C++17 host build with `-Wall -Wextra -Werror`
- synthetic textured-frame motion `(3,-2)` recovered exactly
- blank-frame rejection
- Python packet encode/decode and CRC corruption rejection
- dual-camera translation/yaw-rate separation
- single-camera degraded fallback
- FC Z-gyro bias convergence
- body-to-NED velocity integration
- swarm HMAC round trip and tamper rejection
- unsigned swarm telemetry marked unauthenticated
- formation target and safety-gate behavior
- example TOML load
- hardware-free end-to-end simulation

Run all host checks:

```bash
PYTHONPATH=software/pi/src \
  python3 -m unittest discover -s software/pi/tests -v

PYTHONPATH=software/pi/src \
  python3 -m drone_swarm.main \
    --config software/pi/config/example.toml \
    --simulate --duration 2

g++ -std=c++17 -Wall -Wextra -Werror \
  -Isoftware/xiao_optical_flow/include \
  software/xiao_optical_flow/src/optical_flow.cpp \
  software/xiao_optical_flow/test/test_optical_flow/test_main.cpp \
  -o /tmp/test_optical_flow
/tmp/test_optical_flow
```

GitHub Actions repeats these checks on every push and pull request.

## Not yet validated on physical hardware

- PlatformIO ESP32S3/Arduino integration build
- OV2640 and OV3660 grayscale capture on both actual modules
- ESP32S3 I2C slave behavior at 400 kHz under camera load
- real camera axis, mirror, focal-length and latency calibration
- floor texture/lighting/motion-blur operating envelope
- rangefinder time alignment
- Kakute H7 Mini UART and exact flight-stack parameter set
- ArduPilot/PX4 EKF acceptance and covariance tuning
- Wi-Fi multicast loss/latency with multiple aircraft
- any propeller-on or flight test

These are mandatory bench/log milestones, not optional polish. Autonomous FC
setpoint output remains disabled by default until they are completed.
