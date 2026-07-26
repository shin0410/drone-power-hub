#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>

#include "optical_flow.h"

namespace {

uint8_t texture(int x, int y) {
  return static_cast<uint8_t>(
      ((x * 37 + y * 19 + (x * y * 7)) ^ (x * 11 + y * 23)) & 0xFF);
}

void test_known_translation() {
  constexpr int width = 160;
  constexpr int height = 120;
  constexpr int expected_dx = 3;
  constexpr int expected_dy = -2;
  std::vector<uint8_t> previous(width * height);
  std::vector<uint8_t> current(width * height, 0);
  for (int y = 0; y < height; ++y) {
    for (int x = 0; x < width; ++x) {
      previous[y * width + x] = texture(x, y);
    }
  }
  for (int y = 8; y < height - 8; ++y) {
    for (int x = 8; x < width - 8; ++x) {
      const int destination_x = x + expected_dx;
      const int destination_y = y + expected_dy;
      current[destination_y * width + destination_x] =
          previous[y * width + x];
    }
  }
  const flow::Estimate estimate =
      flow::estimate_block_flow(previous.data(), current.data(), width, height);
  assert(estimate.valid);
  assert(estimate.dx_pixels == expected_dx);
  assert(estimate.dy_pixels == expected_dy);
  assert(estimate.quality > 40);
}

void test_blank_frame_is_invalid() {
  std::vector<uint8_t> image(160 * 120, 127);
  const flow::Estimate estimate =
      flow::estimate_block_flow(image.data(), image.data(), 160, 120);
  assert(!estimate.valid);
  assert(estimate.accepted_blocks == 0);
}

}  // namespace

int main() {
  test_known_translation();
  test_blank_frame_is_invalid();
  std::cout << "optical-flow native tests passed\n";
  return 0;
}
