# XIAO ESP32S3 Sense optical-flow firmware

One firmware image is built for the front camera and one for the rear camera.

| Build | Sensor ID | I2C address |
|---|---:|---:|
| `front` | 1 | `0x42` |
| `rear` | 2 | `0x43` |

## Wiring

Use J6 for front and J7 for rear:

| Hub | XIAO |
|---|---|
| 5V | 5V |
| G | GND |
| SDA | D4 / GPIO5 |
| SCL | D5 / GPIO6 |
| TX | D6 / GPIO43 |
| RX | D7 / GPIO44 |
| SY | D1 / GPIO2 |

The PCB's D3/D4 Schottky diodes isolate the two 5V branches. Do not reverse 5V
and GND. Power off before connecting USB and the hub simultaneously during
initial testing.

## Build and flash

Install VS Code and PlatformIO, open this directory, then:

```bash
pio run -e front -t upload
pio device monitor -b 115200
```

Disconnect that board, connect the second XIAO, then:

```bash
pio run -e rear -t upload
pio device monitor -b 115200
```

The serial monitor should report:

```text
flow sensor 1 ready at I2C 0x42
seq=... flow=(...,...) q=... blocks=.../...
```

If the camera image is inverted relative to the vehicle, change
`CAMERA_VFLIP` or `CAMERA_HMIRROR` in `platformio.ini`, reflash, and update the
Pi camera transform after a controlled translation test.

## Algorithm

The camera captures 160×120 grayscale frames. A grid of textured patches is
matched within a ±5-pixel search window. Ambiguous and low-texture patches are
rejected; the median accepted displacement becomes the frame flow. At roughly
30 fps this is intentionally modest enough for an ESP32S3 while still exposing
quality and saturation instead of silently returning unreliable motion.

Surface texture, lighting, exposure, motion blur and height determine the
usable range. A saturated packet is not used by the Pi estimator.

## Native algorithm test

PlatformIO:

```bash
pio test -e native
```

Or with a host compiler:

```bash
g++ -std=c++17 -Wall -Wextra -Werror \
  -Iinclude src/optical_flow.cpp \
  test/test_optical_flow/test_main.cpp -o /tmp/test_optical_flow
/tmp/test_optical_flow
```

The test synthesizes a textured image shifted by `(3,-2)` pixels and verifies
that the estimator recovers that motion. It does not test the physical camera
driver; the real front and rear units still require bench calibration.
