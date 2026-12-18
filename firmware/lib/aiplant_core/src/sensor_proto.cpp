#include "sensor_proto.h"

namespace proto {

uint8_t crc8_31(const uint8_t* data, size_t len) {
  uint8_t crc = 0xFF;
  for (size_t i = 0; i < len; i++) {
    crc ^= data[i];
    for (int b = 0; b < 8; b++) crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x31) : (uint8_t)(crc << 1);
  }
  return crc;
}

uint8_t crc8_maxim(const uint8_t* data, size_t len) {
  uint8_t crc = 0;
  for (size_t i = 0; i < len; i++) {
    uint8_t in = data[i];
    for (int b = 0; b < 8; b++) {
      uint8_t mix = (crc ^ in) & 0x01;
      crc >>= 1;
      if (mix) crc ^= 0x8C;
      in >>= 1;
    }
  }
  return crc;
}

bool aht30Parse(const uint8_t b[7], float& temp_c, float& rh_pct) {
  if (b[0] & 0x80) return false;                 // 表 9：第 7 位 = 忙，还没测完（读到的是上一次的数）
  if ((b[0] & 0x18) != 0x18) return false;       // 表 9：第 3 位 0 = 没校准的原始数；第 4 位 0 = 芯片里的校准数据坏了
  if (crc8_31(b, 6) != b[6]) return false;       // CRC 不对 = 线上传错了
  uint32_t rh_raw = ((uint32_t)b[1] << 12) | ((uint32_t)b[2] << 4) | (b[3] >> 4);
  uint32_t t_raw = (((uint32_t)b[3] & 0x0F) << 16) | ((uint32_t)b[4] << 8) | b[5];
  rh_pct = rh_raw * 100.0f / 1048576.0f;         // 5.2 第 4 步：RH = S / 2^20 × 100%
  temp_c = t_raw * 200.0f / 1048576.0f - 50.0f;  // T = S / 2^20 × 200 − 50
  return true;
}

bool ds18b20Parse(const uint8_t b[9], float& temp_c) {
  bool all0 = true, allF = true;
  for (int i = 0; i < 9; i++) { if (b[i] != 0x00) all0 = false; if (b[i] != 0xFF) allF = false; }
  if (all0 || allF) return false;                // 线断（全 1）或短路（全 0）：CRC 也可能“碰巧对”
  if (crc8_maxim(b, 8) != b[8]) return false;
  int16_t raw = (int16_t)(((uint16_t)b[1] << 8) | b[0]);
  temp_c = raw / 16.0f;                          // 12 位：每格 1/16 °C
  if (raw == 85 * 16) return false;              // 上电默认值，还没真正转换
  return true;
}

uint8_t mhz19Checksum(const uint8_t b[9]) {
  uint8_t sum = 0;
  for (int i = 1; i < 8; i++) sum += b[i];
  return (uint8_t)((~sum) + 1);
}

void mhz19Command(uint8_t cmd, uint8_t arg, uint8_t out[9]) {
  for (int i = 0; i < 9; i++) out[i] = 0;
  out[0] = 0xFF; out[1] = 0x01; out[2] = cmd; out[3] = arg;
  out[8] = mhz19Checksum(out);
}

bool mhz19Parse(const uint8_t b[9], int& ppm) {
  if (b[0] != 0xFF || b[1] != MHZ_READ) return false;
  if (mhz19Checksum(b) != b[8]) return false;
  ppm = b[2] * 256 + b[3];
  return true;
}

static void putWord(uint8_t* p, uint16_t w) {
  p[0] = w >> 8; p[1] = w & 0xFF;
  p[2] = crc8_31(p, 2);
}

void sgp41Command(uint16_t cmd, float rh_pct, float temp_c, uint8_t out[8]) {
  if (rh_pct < 0) rh_pct = 0;
  if (rh_pct > 100) rh_pct = 100;
  if (temp_c < -45) temp_c = -45;
  if (temp_c > 130) temp_c = 130;
  out[0] = cmd >> 8; out[1] = cmd & 0xFF;
  putWord(out + 2, (uint16_t)(rh_pct * 65535.0f / 100.0f + 0.5f));            // 湿度 → 0–65535
  putWord(out + 5, (uint16_t)((temp_c + 45.0f) * 65535.0f / 175.0f + 0.5f));  // 温度 -45…130 → 0–65535
}

bool sgp41Parse(const uint8_t* b, size_t len, uint16_t& sraw_voc, uint16_t& sraw_nox) {
  if (len < 3 || crc8_31(b, 2) != b[2]) return false;
  sraw_voc = ((uint16_t)b[0] << 8) | b[1];
  sraw_nox = 0;
  if (len >= 6) {
    if (crc8_31(b + 3, 2) != b[5]) return false;
    sraw_nox = ((uint16_t)b[3] << 8) | b[4];
  }
  return true;
}

int fanRpm(uint32_t pulses, uint32_t window_ms, int pulses_per_rev) {
  if (window_ms == 0 || pulses_per_rev <= 0) return 0;
  return (int)((uint64_t)pulses * 60000ULL / ((uint64_t)window_ms * pulses_per_rev));
}

}  // namespace proto
