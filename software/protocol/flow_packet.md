# XIAO optical-flow packet v1

The XIAO firmware publishes the latest measurement over both I2C and UART.
All multi-byte fields are little-endian. One packet is exactly 32 bytes.

| Offset | Type | Field | Unit |
|---:|---|---|---|
| 0 | `uint16` | magic = `0x4F46` (`OF`) | — |
| 2 | `uint8` | version = `1` | — |
| 3 | `uint8` | sensor_id: front=1, rear=2 | — |
| 4 | `uint32` | sequence | frame |
| 8 | `uint32` | capture timestamp | µs since XIAO boot, wrapping |
| 12 | `uint32` | integration interval | µs |
| 16 | `int32` | image flow X, Q16.16 | pixel/s |
| 20 | `int32` | image flow Y, Q16.16 | pixel/s |
| 24 | `uint16` | image width | pixel |
| 26 | `uint16` | image height | pixel |
| 28 | `uint8` | quality | 0–255 |
| 29 | `uint8` | flags | bit field |
| 30 | `uint16` | CRC-16/CCITT-FALSE over bytes 0–29 | — |

Flags:

- bit 0: valid optical-flow estimate
- bit 1: a SYNC rising edge was observed since the previous packet
- bit 2: frame timing or motion was saturated

UART is a raw stream of consecutive packets at 921600 baud. A receiver must
search for the magic bytes and verify the version and CRC before accepting a
packet. I2C front/rear default addresses are `0x42` and `0x43`.

Image flow is feature motion in image coordinates: positive X is right and
positive Y is down in the captured grayscale frame. The Pi configuration owns
the camera-to-body sign/axis transform.
