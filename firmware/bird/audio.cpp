// 寄存器出处（每一个值都来自厂家代码，不是猜的）：
//   ES8311：微雪例程 examples/Arduino-v3.2.0/libraries/es8311/es8311.cpp（乐鑫写的驱动，Apache-2.0），
//           es8311_init → es8311_clock_config → es8311_sample_frequency_config → es8311_fmt_config 的顺序，
//           系数表 {4096000, 16000, 0x01, 0x00, 0x01, 0x01, 0x00, 0x00, 0xff, 0x04, 0x10, 0x10}。
//   ES7210：微雪例程 06_esp_sr/es7210.cpp（乐鑫，Apache-2.0）的 es7210_config_codec，
//           系数表 {4096000, 16000, 0x00, 0x01, 0x01, 0x01, 0x20, 0x00, 0x01, 0x00}，偏压 2.87V、增益 30dB（例程的设置）。
//   I2S：例程用 16000 Hz、16 位、MCLK = 256 × 采样率 = 4.096 MHz。
// 和例程不同的地方：例程 06 还调了 es7210_config_volume(40)，但驱动只接受 -95…32，会报错——我们不调，用芯片默认音量。
// 待查（到货试）：哪个麦克风进左声道、哪个进右声道——现在把左右平均，哪边有声都录得到；音量 50 是例程的值。

#include "audio.h"
#include <Arduino.h>
#include <Wire.h>
#include <HTTPClient.h>
#include <esp_task_wdt.h>
#include <driver/i2s.h>
#include "cam_pins.h"
#include "expander.h"
#include "wav.h"

namespace audio {

constexpr uint32_t RATE = 16000;
constexpr uint32_t MAX_MS = 30000;                           // S21：最长 30 秒（Q10 人定）
constexpr size_t MAX_SAMPLES = RATE * MAX_MS / 1000;         // 48 万个点 = 960 KB
constexpr size_t MAX_REPLY = 2 * RATE * 30 + wav::HEADER;    // 电脑回的声音最长也 30 秒
constexpr int VOLUME = 50;                                   // 0–100；例程 EXAMPLE_VOICE_VOLUME 50
constexpr i2s_port_t PORT = I2S_NUM_0;

static uint8_t* rec = nullptr;     // [44 字节 WAV 头][录音]
static uint8_t* reply = nullptr;
static size_t nrec = 0;            // 录了多少个点
static bool ok_ = false, recording = false;

// ---------- I²C 读写寄存器：[地址][寄存器][值] ----------
static bool wr(uint8_t dev, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(dev); Wire.write(reg); Wire.write(val);
  return Wire.endTransmission(true) == 0;
}
static uint8_t rd(uint8_t dev, uint8_t reg) {
  Wire.beginTransmission(dev); Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return 0;
  Wire.requestFrom((int)dev, 1);
  return Wire.available() ? Wire.read() : 0;
}

static bool es8311Init() {
  const uint8_t A = i2caddr::ES8311;
  bool ok = wr(A, 0x00, 0x1F);                       // 复位
  delay(20);
  ok &= wr(A, 0x00, 0x00);
  ok &= wr(A, 0x00, 0x80);                           // 上电
  ok &= wr(A, 0x01, 0x3F);                           // 时钟全开，MCLK 从 MCLK 脚来
  ok &= wr(A, 0x06, rd(A, 0x06) & ~0x20);            // SCLK 不反相
  // 采样率 16000、MCLK 4.096 MHz：pre_div 1、pre_multi 0、adc_div 1、dac_div 1、fs_mode 0、lrck 0x00FF、bclk_div 4、osr 0x10
  ok &= wr(A, 0x02, (rd(A, 0x02) & 0x07) | ((1 - 1) << 5) | (0 << 3));
  ok &= wr(A, 0x03, (0 << 6) | 0x10);
  ok &= wr(A, 0x04, 0x10);
  ok &= wr(A, 0x05, ((1 - 1) << 4) | (1 - 1));
  ok &= wr(A, 0x06, (rd(A, 0x06) & 0xE0) | (4 - 1));
  ok &= wr(A, 0x07, (rd(A, 0x07) & 0xC0) | 0x00);
  ok &= wr(A, 0x08, 0xFF);
  ok &= wr(A, 0x00, rd(A, 0x00) & 0xBF);             // 从机模式（时钟由 ESP32 给）
  ok &= wr(A, 0x09, 0x0C);                           // 进来的数据 16 位
  ok &= wr(A, 0x0A, 0x0C);                           // 出去的数据 16 位
  ok &= wr(A, 0x0D, 0x01);                           // 模拟电路上电
  ok &= wr(A, 0x0E, 0x02);
  ok &= wr(A, 0x12, 0x00);                           // DAC 上电
  ok &= wr(A, 0x13, 0x10);                           // 输出驱动
  ok &= wr(A, 0x1C, 0x6A);
  ok &= wr(A, 0x37, 0x08);
  ok &= wr(A, 0x32, VOLUME == 0 ? 0 : (uint8_t)(VOLUME * 256 / 100 - 1));   // 音量
  ok &= wr(A, 0x17, 0xC8);                           // 例程 es8311_microphone_config(false)
  ok &= wr(A, 0x14, 0x1A);
  return ok;
}

static bool es7210Init() {
  const uint8_t A = i2caddr::ES7210;
  static const uint8_t seq[][2] = {
    {0x00, 0xFF}, {0x00, 0x32},                      // 复位
    {0x09, 0x30}, {0x0A, 0x30},
    {0x23, 0x2A}, {0x22, 0x0A}, {0x21, 0x2A}, {0x20, 0x0A},   // 高通滤波（去直流）
    {0x11, 0x60}, {0x12, 0x00},                      // 标准 I2S、16 位、不用 TDM
    {0x40, 0xC3},
    {0x41, 0x70}, {0x42, 0x70},                      // 麦克风偏压 2.87V
    {0x43, 0x1A}, {0x44, 0x1A}, {0x45, 0x1A}, {0x46, 0x1A},   // 增益 30dB
    {0x47, 0x08}, {0x48, 0x08}, {0x49, 0x08}, {0x4A, 0x08},
    {0x07, 0x20}, {0x02, 0xC1}, {0x04, 0x01}, {0x05, 0x00},   // 16000 Hz、MCLK 4.096 MHz
    {0x06, 0x04},
    {0x4B, 0x0F}, {0x4C, 0x0F},
    {0x00, 0x71}, {0x00, 0x41},                      // 开始工作
  };
  bool ok = true;
  for (auto& r : seq) ok &= wr(A, r[0], r[1]);
  return ok;
}

static bool i2sInit() {
  i2s_config_t c = {};
  c.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX | I2S_MODE_RX);
  c.sample_rate = RATE;
  c.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
  c.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;      // 两个声道一起收发
  c.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  c.dma_buf_count = 8; c.dma_buf_len = 256;          // 8 × 256 个点 ≈ 128 ms：主循环 10 ms 来取一次，够了
  c.use_apll = false;
  c.tx_desc_auto_clear = true;                        // 没有声音要放时自动送 0（安静）
  c.mclk_multiple = I2S_MCLK_MULTIPLE_256;
  if (i2s_driver_install(PORT, &c, 0, nullptr) != ESP_OK) return false;
  i2s_pin_config_t p = {};
  p.mck_io_num = audiopin::MCLK; p.bck_io_num = audiopin::SCLK; p.ws_io_num = audiopin::LRCK;
  p.data_out_num = audiopin::DOUT; p.data_in_num = audiopin::DIN;
  return i2s_set_pin(PORT, &p) == ESP_OK;
}

bool begin() {
  rec = (uint8_t*)ps_malloc(wav::HEADER + MAX_SAMPLES * 2);
  reply = (uint8_t*)ps_malloc(MAX_REPLY);
  if (!rec || !reply) { Serial.println("[声音] 没有 PSRAM，录不了音"); return false; }
  expander::set(exio::PA_EN, false);                  // 功放先关着，放的时候才开（不放时没有底噪）
  // 顺序照例程：先用 I²C 设好两颗芯片，再开 I2S（例程 03：es8311_codec_init → setupI2S；06：es7210_init → i2s.begin）
  bool a = es8311Init(), b = es7210Init();
  bool i2s = i2sInit();
  ok_ = i2s && a && b;
  Serial.printf("[声音] I2S %s，喇叭芯片 ES8311 %s，麦克风芯片 ES7210 %s\n", i2s ? "好" : "坏", a ? "好" : "坏", b ? "好" : "坏");
  return ok_;
}

bool ok() { return ok_; }

void recordStart() {
  if (!ok_) return;
  nrec = 0; recording = true;
  i2s_zero_dma_buffer(PORT);
  int16_t junk[256]; size_t got;
  while (i2s_read(PORT, junk, sizeof junk, &got, 0) == ESP_OK && got > 0) {}   // 扔掉开始前攒的旧声音
}

void recordPoll() {
  if (!ok_ || !recording) return;
  int16_t buf[512];   // 256 对（左、右）
  size_t got = 0;
  int16_t* out = (int16_t*)(rec + wav::HEADER);
  while (i2s_read(PORT, buf, sizeof buf, &got, 0) == ESP_OK && got > 0) {
    size_t frames = got / 4;
    for (size_t i = 0; i < frames && nrec < MAX_SAMPLES; i++)
      out[nrec++] = (int16_t)(((int32_t)buf[2 * i] + buf[2 * i + 1]) / 2);   // 左右平均（哪个麦克风在哪边待查）
    if (nrec >= MAX_SAMPLES) break;
  }
}

uint32_t recordedMs() { return (uint32_t)(nrec * 1000 / RATE); }

void recordDiscard() {
  recording = false;
  if (rec) memset(rec, 0, wav::HEADER + nrec * 2);   // 不留在内存里（S23）
  nrec = 0;
}

static void play(const uint8_t* pcm, size_t samples) {
  expander::set(exio::PA_EN, true);                   // 例程：放音前 IO_EXTENSION_Output(IO_4, 1)
  delay(5);
  int16_t buf[512];
  const int16_t* in = (const int16_t*)pcm;
  for (size_t i = 0; i < samples;) {
    size_t n = 0;
    for (; n < 256 && i < samples; n++, i++) { buf[2 * n] = in[i]; buf[2 * n + 1] = in[i]; }   // 单声道 → 左右一样
    size_t w;
    i2s_write(PORT, buf, n * 4, &w, pdMS_TO_TICKS(500));
    esp_task_wdt_reset();
  }
  delay(150);                                         // 等最后一段从 DMA 里放完
  expander::set(exio::PA_EN, false);
}

Result uploadAndPlay(const char* url) {
  recording = false;
  if (!ok_) return Result::NO_AUDIO;
  if (nrec < RATE / 4) { recordDiscard(); return Result::EMPTY; }   // 不到 0.25 秒：手滑按了一下，不传
  wav::writeHeader(rec, nrec * 2, RATE);
  Result r = Result::UPLOAD_FAILED;
  if (url && url[0]) {
    HTTPClient http;
    http.setTimeout(20000);
    http.begin(url);
    http.addHeader("Content-Type", "audio/wav");
    esp_task_wdt_reset();
    int code = http.POST(rec, wav::HEADER + nrec * 2);
    esp_task_wdt_reset();
    Serial.printf("[声音] 上传 %u 毫秒的录音，电脑回 %d\n", (unsigned)recordedMs(), code);
    if (code == 204) r = Result::NO_REPLY;                               // 电脑收到了，但不说话
    else if (code >= 200 && code < 300) {
      WiFiClient* s = http.getStreamPtr();
      size_t n = 0;
      int expect = http.getSize();                                        // -1 = 不知道多长
      uint32_t t0 = millis();
      while (n < MAX_REPLY && (expect < 0 || (int)n < expect) && millis() - t0 < 20000) {
        int avail = s->available();
        if (avail > 0) n += s->readBytes(reply + n, (size_t)avail < MAX_REPLY - n ? (size_t)avail : MAX_REPLY - n);
        else if (!s->connected()) break;
        else delay(5);
        esp_task_wdt_reset();
      }
      wav::Info info;
      if (wav::parse(reply, n, info) && info.rate == RATE && info.bits == 16 && info.channels == 1) {
        play(reply + info.data_off, info.data_len / 2);
        r = Result::OK;
      } else {
        Serial.printf("[声音] 电脑回的不是 16000Hz、16 位、单声道的 WAV（%u 字节），不放\n", (unsigned)n);
        r = Result::BAD_REPLY;
      }
    }
    http.end();
  }
  recordDiscard();   // 传完就清掉，录音只留在电脑上（S23）
  return r;
}

}  // namespace audio
