// 录音和放音用的 WAV 头的测试
#pragma once
#include "wav.h"
#include <string.h>

static void check(const char* name, bool ok);

static void testWav() {
  uint8_t h[64] = {};
  wav::writeHeader(h, 32000, 16000);
  check("WAV：头是 RIFF…WAVE", !memcmp(h, "RIFF", 4) && !memcmp(h + 8, "WAVE", 4));
  check("WAV：文件总长 = 36 + 数据", wav::get32(h + 4) == 36 + 32000);
  check("WAV：每秒字节数 = 16000 × 2", wav::get32(h + 28) == 32000);
  wav::Info i;
  check("WAV：自己写的能读回来", wav::parse(h, sizeof h, i) && i.rate == 16000 && i.bits == 16 && i.channels == 1 && i.data_off == 44);
  check("WAV：数据只收到一部分 → 只用收到的", i.data_len == sizeof h - 44);
  // 中间夹一个 LIST 块（很多软件导出的 WAV 有）
  uint8_t b[80] = {};
  memcpy(b, h, 36);
  memcpy(b + 36, "LIST", 4); wav::put32(b + 40, 4); memcpy(b + 44, "abcd", 4);
  memcpy(b + 48, "data", 4); wav::put32(b + 52, 8);
  check("WAV：跳过 LIST 块找到声音", wav::parse(b, 64, i) && i.data_off == 56 && i.data_len == 8);
  uint8_t m[64]; memcpy(m, h, 64); wav::put16(m + 20, 3);   // 3 = 浮点，不是 PCM
  check("WAV：不是 PCM → 不放", !wav::parse(m, sizeof m, i));
  check("WAV：不是 WAV（比如 MP3）→ 不放", !wav::parse((const uint8_t*)"ID3\x04\x00\x00\x00\x00\x00\x00\x00\x00", 12, i));
  check("WAV：太短 → 不放", !wav::parse(h, 8, i));
}
