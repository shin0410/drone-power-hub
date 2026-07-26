#include <Arduino.h>
#include <Wire.h>
#include <esp_camera.h>
#include <esp_heap_caps.h>
#include <esp_timer.h>

#include <algorithm>
#include <cmath>
#include <cstring>

#include "flow_packet.h"
#include "optical_flow.h"

#ifndef FLOW_SENSOR_ID
#define FLOW_SENSOR_ID 1
#endif

#ifndef FLOW_I2C_ADDRESS
#define FLOW_I2C_ADDRESS 0x42
#endif

#ifndef CAMERA_VFLIP
#define CAMERA_VFLIP 0
#endif

#ifndef CAMERA_HMIRROR
#define CAMERA_HMIRROR 0
#endif

namespace {

// Official XIAO ESP32S3 Sense expansion-board camera wiring.
constexpr int kCameraXclk = 10;
constexpr int kCameraSiod = 40;
constexpr int kCameraSioc = 39;
constexpr int kCameraD0 = 15;
constexpr int kCameraD1 = 17;
constexpr int kCameraD2 = 18;
constexpr int kCameraD3 = 16;
constexpr int kCameraD4 = 14;
constexpr int kCameraD5 = 12;
constexpr int kCameraD6 = 11;
constexpr int kCameraD7 = 48;
constexpr int kCameraVsync = 38;
constexpr int kCameraHref = 47;
constexpr int kCameraPclk = 13;
constexpr int kCameraPwdn = -1;
constexpr int kCameraReset = -1;

constexpr int kExternalSda = 5;   // XIAO D4
constexpr int kExternalScl = 6;   // XIAO D5
constexpr int kUartTx = 43;       // XIAO D6
constexpr int kUartRx = 44;       // XIAO D7
constexpr int kSyncInput = 2;     // XIAO D1
constexpr uint32_t kFlowUartBaud = 921600;
constexpr uint32_t kMinimumFramePeriodUs = 30000;

portMUX_TYPE g_packet_lock = portMUX_INITIALIZER_UNLOCKED;
flow::Packet g_latest_packet{};
volatile uint32_t g_sync_timestamp_us = 0;
volatile bool g_sync_seen = false;

uint8_t* g_previous_frame = nullptr;
size_t g_previous_capacity = 0;
uint32_t g_previous_capture_us = 0;
uint32_t g_sequence = 0;

void IRAM_ATTR on_sync_rising() {
  g_sync_timestamp_us = static_cast<uint32_t>(esp_timer_get_time());
  g_sync_seen = true;
}

void on_i2c_receive(int count) {
  while (count-- > 0 && Wire.available()) {
    (void)Wire.read();
  }
}

void on_i2c_request() {
  flow::Packet snapshot;
  portENTER_CRITICAL(&g_packet_lock);
  snapshot = g_latest_packet;
  portEXIT_CRITICAL(&g_packet_lock);
  Wire.write(reinterpret_cast<const uint8_t*>(&snapshot), sizeof(snapshot));
}

bool initialize_camera() {
  camera_config_t config{};
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = kCameraD0;
  config.pin_d1 = kCameraD1;
  config.pin_d2 = kCameraD2;
  config.pin_d3 = kCameraD3;
  config.pin_d4 = kCameraD4;
  config.pin_d5 = kCameraD5;
  config.pin_d6 = kCameraD6;
  config.pin_d7 = kCameraD7;
  config.pin_xclk = kCameraXclk;
  config.pin_pclk = kCameraPclk;
  config.pin_vsync = kCameraVsync;
  config.pin_href = kCameraHref;
  config.pin_sccb_sda = kCameraSiod;
  config.pin_sccb_scl = kCameraSioc;
  config.pin_pwdn = kCameraPwdn;
  config.pin_reset = kCameraReset;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_GRAYSCALE;
  config.frame_size = FRAMESIZE_QQVGA;  // 160x120
  config.jpeg_quality = 15;
  config.fb_count = 2;
  config.grab_mode = CAMERA_GRAB_LATEST;
  config.fb_location = CAMERA_FB_IN_PSRAM;

  const esp_err_t error = esp_camera_init(&config);
  if (error != ESP_OK) {
    Serial.printf("camera init failed: 0x%04x\n", error);
    return false;
  }
  sensor_t* sensor = esp_camera_sensor_get();
  if (sensor != nullptr) {
    sensor->set_vflip(sensor, CAMERA_VFLIP);
    sensor->set_hmirror(sensor, CAMERA_HMIRROR);
    sensor->set_framesize(sensor, FRAMESIZE_QQVGA);
  }
  return true;
}

void publish(flow::Packet packet) {
  flow::finalize(packet);
  portENTER_CRITICAL(&g_packet_lock);
  g_latest_packet = packet;
  portEXIT_CRITICAL(&g_packet_lock);
  Serial1.write(reinterpret_cast<const uint8_t*>(&packet), sizeof(packet));
}

int32_t pixels_per_second_q16(float displacement, uint32_t dt_us) {
  if (dt_us == 0) {
    return 0;
  }
  const double pixels_per_second =
      static_cast<double>(displacement) * 1000000.0 / dt_us;
  const double q16 = pixels_per_second * 65536.0;
  return static_cast<int32_t>(
      std::clamp(q16, static_cast<double>(INT32_MIN),
                 static_cast<double>(INT32_MAX)));
}

}  // namespace

void setup() {
  Serial.begin(115200);
  Serial1.begin(kFlowUartBaud, SERIAL_8N1, kUartRx, kUartTx);
  pinMode(kSyncInput, INPUT_PULLDOWN);
  attachInterrupt(digitalPinToInterrupt(kSyncInput), on_sync_rising, RISING);

  flow::Packet initial{};
  initial.magic = flow::kMagic;
  initial.version = flow::kProtocolVersion;
  initial.sensor_id = FLOW_SENSOR_ID;
  flow::finalize(initial);
  g_latest_packet = initial;

  Wire.begin(static_cast<uint8_t>(FLOW_I2C_ADDRESS), kExternalSda, kExternalScl,
             400000);
  Wire.onReceive(on_i2c_receive);
  Wire.onRequest(on_i2c_request);

  if (!psramFound()) {
    Serial.println("PSRAM not found; optical flow cannot start");
    return;
  }
  if (!initialize_camera()) {
    return;
  }
  Serial.printf("flow sensor %u ready at I2C 0x%02x\n", FLOW_SENSOR_ID,
                FLOW_I2C_ADDRESS);
}

void loop() {
  static uint32_t last_attempt_us = 0;
  const uint32_t now_us = static_cast<uint32_t>(esp_timer_get_time());
  if (now_us - last_attempt_us < kMinimumFramePeriodUs) {
    delay(1);
    return;
  }
  last_attempt_us = now_us;

  camera_fb_t* frame = esp_camera_fb_get();
  if (frame == nullptr || frame->format != PIXFORMAT_GRAYSCALE) {
    if (frame != nullptr) {
      esp_camera_fb_return(frame);
    }
    delay(5);
    return;
  }
  const size_t required = frame->width * frame->height;
  if (frame->len < required) {
    esp_camera_fb_return(frame);
    delay(5);
    return;
  }
  if (g_previous_capacity < required) {
    if (g_previous_frame != nullptr) {
      heap_caps_free(g_previous_frame);
    }
    g_previous_frame = static_cast<uint8_t*>(
        heap_caps_malloc(required, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    g_previous_capacity = g_previous_frame == nullptr ? 0 : required;
  }
  if (g_previous_frame == nullptr) {
    esp_camera_fb_return(frame);
    delay(20);
    return;
  }

  const uint32_t capture_us = static_cast<uint32_t>(esp_timer_get_time());
  const uint32_t dt_us = capture_us - g_previous_capture_us;
  flow::Estimate estimate;
  if (g_previous_capture_us != 0 && dt_us < 250000U) {
    estimate = flow::estimate_block_flow(
        g_previous_frame, frame->buf, static_cast<uint16_t>(frame->width),
        static_cast<uint16_t>(frame->height));
  }

  std::memcpy(g_previous_frame, frame->buf, required);
  g_previous_capture_us = capture_us;
  const uint16_t width = static_cast<uint16_t>(frame->width);
  const uint16_t height = static_cast<uint16_t>(frame->height);
  esp_camera_fb_return(frame);

  flow::Packet packet{};
  packet.magic = flow::kMagic;
  packet.version = flow::kProtocolVersion;
  packet.sensor_id = FLOW_SENSOR_ID;
  packet.sequence = ++g_sequence;
  packet.capture_us = capture_us;
  packet.dt_us = dt_us;
  packet.flow_x_q16 = pixels_per_second_q16(estimate.dx_pixels, dt_us);
  packet.flow_y_q16 = pixels_per_second_q16(estimate.dy_pixels, dt_us);
  packet.width = width;
  packet.height = height;
  packet.quality = estimate.quality;
  if (estimate.valid) {
    packet.flags |= flow::kValid;
  }
  if (estimate.saturated) {
    packet.flags |= flow::kSaturated;
  }
  noInterrupts();
  if (g_sync_seen) {
    packet.flags |= flow::kSyncSeen;
    g_sync_seen = false;
  }
  interrupts();
  publish(packet);

  static uint32_t last_log_ms = 0;
  if (millis() - last_log_ms >= 1000U) {
    last_log_ms = millis();
    Serial.printf("seq=%lu flow=(%.1f,%.1f) q=%u blocks=%u/%u\n",
                  static_cast<unsigned long>(packet.sequence),
                  packet.flow_x_q16 / 65536.0F,
                  packet.flow_y_q16 / 65536.0F, packet.quality,
                  estimate.accepted_blocks, estimate.tested_blocks);
  }
}
