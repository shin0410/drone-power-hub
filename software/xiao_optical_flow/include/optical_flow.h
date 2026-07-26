#pragma once

#include <stdint.h>

namespace flow {

struct Estimate {
  float dx_pixels = 0.0F;
  float dy_pixels = 0.0F;
  uint8_t quality = 0;
  uint16_t accepted_blocks = 0;
  uint16_t tested_blocks = 0;
  bool valid = false;
  bool saturated = false;
};

struct Tuning {
  uint8_t search_radius = 5;
  uint8_t patch_radius = 3;
  uint8_t grid_step = 16;
  uint16_t minimum_texture = 360;
  uint8_t minimum_blocks = 8;
};

Estimate estimate_block_flow(const uint8_t* previous,
                             const uint8_t* current,
                             uint16_t width,
                             uint16_t height,
                             const Tuning& tuning = Tuning{});

}  // namespace flow
