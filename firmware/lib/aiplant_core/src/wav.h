// WAV 文件头（M7 录音和放音）。纯逻辑，可以测试。
//
// WAV = 44 字节的“说明”（多少声道、每秒多少个点、每个点几位）+ 后面的声音数据。
// 小鸟录的音：16000 点/秒、16 位、单声道（课程第 38 课）。电脑回的声音也必须是这个格式，不对就不放。

#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>

namespace wav {

constexpr size_t HEADER = 44;

inline void put32(uint8_t* p, uint32_t v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }
inline void put16(uint8_t* p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
inline uint32_t get32(const uint8_t* p) { return p[0] | (p[1] << 8) | (p[2] << 16) | ((uint32_t)p[3] << 24); }
inline uint16_t get16(const uint8_t* p) { return p[0] | (p[1] << 8); }

// 写 44 字节的头：data_bytes = 后面声音数据有多少字节
inline void writeHeader(uint8_t* h, uint32_t data_bytes, uint32_t rate, uint16_t channels = 1, uint16_t bits = 16) {
  memcpy(h, "RIFF", 4); put32(h + 4, 36 + data_bytes); memcpy(h + 8, "WAVE", 4);
  memcpy(h + 12, "fmt ", 4); put32(h + 16, 16); put16(h + 20, 1);          // 1 = PCM（不压缩）
  put16(h + 22, channels); put32(h + 24, rate);
  put32(h + 28, rate * channels * bits / 8); put16(h + 32, channels * bits / 8); put16(h + 34, bits);
  memcpy(h + 36, "data", 4); put32(h + 40, data_bytes);
}

struct Info { uint32_t rate = 0; uint16_t channels = 0, bits = 0; size_t data_off = 0, data_len = 0; };

// 读头：一块一块找（fmt、data），中间夹着别的块（比如 LIST）也能跳过去。不是 PCM WAV 就返回 false
inline bool parse(const uint8_t* b, size_t n, Info& out) {
  if (n < 12 || memcmp(b, "RIFF", 4) || memcmp(b + 8, "WAVE", 4)) return false;
  size_t p = 12;
  bool fmt = false;
  Info t;
  while (p + 8 <= n) {
    uint32_t len = get32(b + p + 4);
    const uint8_t* d = b + p + 8;
    if (!memcmp(b + p, "fmt ", 4)) {
      if (len < 16 || p + 8 + 16 > n || get16(d) != 1) return false;   // 只认 PCM
      t.channels = get16(d + 2); t.rate = get32(d + 4); t.bits = get16(d + 14);
      fmt = true;
    } else if (!memcmp(b + p, "data", 4)) {
      if (!fmt) return false;
      t.data_off = p + 8;
      t.data_len = (len <= n - t.data_off) ? len : n - t.data_off;    // 文件被截短了就只用收到的部分
      out = t;
      return true;
    }
    if (len > n) return false;
    p += 8 + len + (len & 1);   // 块长度是奇数时后面补一个字节
  }
  return false;
}

}  // namespace wav
