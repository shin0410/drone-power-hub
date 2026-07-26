#pragma once

#include <stddef.h>
#include <stdint.h>

namespace flow {

constexpr uint16_t kMagic = 0x4F46;
constexpr uint8_t kProtocolVersion = 1;

enum PacketFlags : uint8_t {
  kValid = 1U << 0,
  kSyncSeen = 1U << 1,
  kSaturated = 1U << 2,
};

#pragma pack(push, 1)
struct Packet {
  uint16_t magic;
  uint8_t version;
  uint8_t sensor_id;
  uint32_t sequence;
  uint32_t capture_us;
  uint32_t dt_us;
  int32_t flow_x_q16;
  int32_t flow_y_q16;
  uint16_t width;
  uint16_t height;
  uint8_t quality;
  uint8_t flags;
  uint16_t crc;
};
#pragma pack(pop)

static_assert(sizeof(Packet) == 32, "flow packet must remain 32 bytes");

inline uint16_t crc16_ccitt(const uint8_t* data, size_t length) {
  uint16_t crc = 0xFFFF;
  for (size_t i = 0; i < length; ++i) {
    crc ^= static_cast<uint16_t>(data[i]) << 8;
    for (uint8_t bit = 0; bit < 8; ++bit) {
      crc = (crc & 0x8000U) ? static_cast<uint16_t>((crc << 1) ^ 0x1021U)
                            : static_cast<uint16_t>(crc << 1);
    }
  }
  return crc;
}

inline void finalize(Packet& packet) {
  packet.crc = crc16_ccitt(reinterpret_cast<const uint8_t*>(&packet),
                          sizeof(Packet) - sizeof(packet.crc));
}

}  // namespace flow
