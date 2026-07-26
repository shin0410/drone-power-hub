#include "optical_flow.h"

#include <algorithm>
#include <array>
#include <cstdlib>

namespace flow {
namespace {

constexpr size_t kMaximumVectors = 96;

uint32_t patch_sad(const uint8_t* previous,
                   const uint8_t* current,
                   uint16_t width,
                   int x,
                   int y,
                   int dx,
                   int dy,
                   int radius) {
  uint32_t sad = 0;
  for (int py = -radius; py <= radius; ++py) {
    const int previous_row = (y + py) * width;
    const int current_row = (y + py + dy) * width;
    for (int px = -radius; px <= radius; ++px) {
      sad += static_cast<uint32_t>(
          std::abs(static_cast<int>(previous[previous_row + x + px]) -
                   static_cast<int>(current[current_row + x + px + dx])));
    }
  }
  return sad;
}

uint32_t patch_texture(const uint8_t* image,
                       uint16_t width,
                       int x,
                       int y,
                       int radius) {
  uint32_t texture = 0;
  for (int py = -radius; py <= radius; ++py) {
    const int row = (y + py) * width;
    for (int px = -radius; px <= radius; ++px) {
      const int index = row + x + px;
      texture += static_cast<uint32_t>(
          std::abs(static_cast<int>(image[index + 1]) -
                   static_cast<int>(image[index - 1])));
      texture += static_cast<uint32_t>(
          std::abs(static_cast<int>(image[index + width]) -
                   static_cast<int>(image[index - width])));
    }
  }
  return texture;
}

int8_t median(std::array<int8_t, kMaximumVectors>& values, size_t count) {
  std::sort(values.begin(), values.begin() + static_cast<long>(count));
  if ((count & 1U) != 0U) {
    return values[count / 2];
  }
  return static_cast<int8_t>(
      (static_cast<int>(values[count / 2 - 1]) +
       static_cast<int>(values[count / 2])) /
      2);
}

}  // namespace

Estimate estimate_block_flow(const uint8_t* previous,
                             const uint8_t* current,
                             uint16_t width,
                             uint16_t height,
                             const Tuning& tuning) {
  Estimate result;
  if (previous == nullptr || current == nullptr || width < 48 || height < 36 ||
      tuning.search_radius < 1 || tuning.patch_radius < 1 ||
      tuning.grid_step < 4) {
    return result;
  }

  std::array<int8_t, kMaximumVectors> vectors_x{};
  std::array<int8_t, kMaximumVectors> vectors_y{};
  size_t vector_count = 0;
  const int margin =
      static_cast<int>(tuning.search_radius + tuning.patch_radius + 2);

  for (int y = margin; y < static_cast<int>(height) - margin;
       y += tuning.grid_step) {
    for (int x = margin; x < static_cast<int>(width) - margin;
         x += tuning.grid_step) {
      if (result.tested_blocks < UINT16_MAX) {
        ++result.tested_blocks;
      }
      if (patch_texture(previous, width, x, y, tuning.patch_radius) <
          tuning.minimum_texture) {
        continue;
      }

      uint32_t best_score = UINT32_MAX;
      uint32_t second_score = UINT32_MAX;
      int8_t best_dx = 0;
      int8_t best_dy = 0;
      for (int dy = -tuning.search_radius; dy <= tuning.search_radius; ++dy) {
        for (int dx = -tuning.search_radius; dx <= tuning.search_radius; ++dx) {
          const uint32_t score = patch_sad(previous, current, width, x, y, dx,
                                           dy, tuning.patch_radius);
          if (score < best_score) {
            second_score = best_score;
            best_score = score;
            best_dx = static_cast<int8_t>(dx);
            best_dy = static_cast<int8_t>(dy);
          } else if (score < second_score) {
            second_score = score;
          }
        }
      }

      // Reject ambiguous matches. The additive term keeps exact low-SAD
      // matches from failing because both scores are small.
      if (second_score != UINT32_MAX &&
          best_score * 8U > second_score * 7U + 24U) {
        continue;
      }
      if (vector_count < kMaximumVectors) {
        vectors_x[vector_count] = best_dx;
        vectors_y[vector_count] = best_dy;
        ++vector_count;
      }
    }
  }

  result.accepted_blocks = static_cast<uint16_t>(vector_count);
  if (vector_count < tuning.minimum_blocks || result.tested_blocks == 0) {
    return result;
  }

  result.dx_pixels = static_cast<float>(median(vectors_x, vector_count));
  result.dy_pixels = static_cast<float>(median(vectors_y, vector_count));
  result.saturated =
      std::abs(result.dx_pixels) >= tuning.search_radius ||
      std::abs(result.dy_pixels) >= tuning.search_radius;
  const uint32_t accepted_quality =
      static_cast<uint32_t>(vector_count) * 255U / result.tested_blocks;
  result.quality =
      static_cast<uint8_t>(std::min<uint32_t>(255U, accepted_quality));
  result.valid = !result.saturated && result.quality >= 24U;
  return result;
}

}  // namespace flow
