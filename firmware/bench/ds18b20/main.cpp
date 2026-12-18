// aiplant 台架测试：DS18B20 防水温度探头（裸 ESP32-S3-DevKitC，控制板还没焊）
//
// 两个用途：
//   1. 先确认探头本身好不好（能找到、读数对、CRC 对）。
//   2. 用同一根探头测 PTC 加热器（12V 50W DQ-54B2）外框/耳朵的温度：风扇吹着，连续 30 分钟，
//      看最高到多少度 → 决定加热盒用 PETG 还是 ASA、温度保险丝选多少度。
//
// 接线（只要 3 根线）：
//   探头红线 → 3V3
//   探头黑线 → GND
//   探头黄线（数据 DQ）→ GPIO21（和正式固件 control/pins.h 的 WATER_TEMP 同一个脚）
//   最好再加一个 4.7kΩ 电阻：一头接 3V3，一头接黄线（DS18B20 数据手册推荐的上拉）。
//   没有 4.7kΩ 时，本程序打开 ESP32 自己的内部上拉（典型约 45kΩ，ESP32-S3 数据手册 DC 特性表）
//   ——太弱了，短线可能能用，读不稳就一定要加 4.7kΩ。
//
// 串口（115200）每 2 秒一行：已过时间 分:秒、当前温度、到目前为止的最高温度。
// 在串口里输入 r 回车：计时和最高温度清零（开 PTC 那一刻按一下，就从 00:00 开始算 30 分钟）。
//
// 出处：DS18B20 数据手册（Maxim / Analog Devices）：
//   - 量程 −55…+125°C；12 位每格 0.0625°C；转换最长 750ms
//   - 命令：0x33 读 ROM、0xCC 跳过 ROM、0x44 开始转换、0xBE 读暂存器
//   - ROM 第 1 字节是“家族码”，DS18B20 = 0x28；ROM 和暂存器最后 1 字节都是 CRC-8（x^8+x^5+x^4+1）
//   - 上电后暂存器里的温度是 +85°C（0x0550），还没转换过就读会读到它
//   - 读时隙：主机拉低后 15µs 内数据有效，要在 15µs 内采样
//
// 安全：本程序只碰 GPIO21 一根脚。PTC 是你另外用 12V 电源接的，程序不控制它——
// 看到警告要自己拔 PTC 的电。

#include <Arduino.h>

const int DQ = 21;                 // 黄线
const float WARN_C = 110.0;        // 到这个温度就喊停（探头上限 125°C，线缆密封可能更低）
const uint32_t PERIOD_MS = 2000;   // 每 2 秒读一次

// ======================= 1-Wire：一根线收发 =======================
// “开漏 + 上拉”：写 LOW = 把线拉到地；写 HIGH = 松手，让上拉电阻把线拉回高。
// 这样 ESP32 永远不会主动输出高电平去和传感器“顶牛”。
void owLow()     { digitalWrite(DQ, LOW); }
void owRelease() { digitalWrite(DQ, HIGH); }

// 复位：拉低 480µs，松手，传感器会拉低一下回答“我在”
bool owReset() {
  owLow();
  delayMicroseconds(480);
  noInterrupts();                  // 时间很短的这几步不许被打断
  owRelease();
  delayMicroseconds(70);
  bool present = digitalRead(DQ) == LOW;
  interrupts();
  delayMicroseconds(410);
  return present;
}

void owWriteBit(bool bit) {
  noInterrupts();
  owLow();
  delayMicroseconds(bit ? 6 : 60); // 写 1：短拉低；写 0：长拉低
  owRelease();
  delayMicroseconds(bit ? 64 : 10);
  interrupts();
}

// 读一位：拉低 2µs 就松手，等到第 13µs 左右再看线。
// 正式固件用 6µs+9µs；这里拉低更短、看得更晚，是给弱的内部上拉多一点时间把线拉回高（仍在 15µs 以内）。
bool owReadBit() {
  noInterrupts();
  owLow();
  delayMicroseconds(2);
  owRelease();
  delayMicroseconds(11);
  bool bit = digitalRead(DQ);
  interrupts();
  delayMicroseconds(50);
  return bit;
}

void owWrite(uint8_t v) {
  for (int i = 0; i < 8; i++) owWriteBit((v >> i) & 1);   // 低位先发
}
uint8_t owRead() {
  uint8_t v = 0;
  for (int i = 0; i < 8; i++) if (owReadBit()) v |= 1 << i;
  return v;
}

// DS18B20 的 CRC-8（数据手册“CRC Generation”）
uint8_t crc8(const uint8_t *d, int n) {
  uint8_t crc = 0;
  for (int i = 0; i < n; i++) {
    uint8_t b = d[i];
    for (int j = 0; j < 8; j++) {
      uint8_t mix = (crc ^ b) & 1;
      crc >>= 1;
      if (mix) crc ^= 0x8C;
      b >>= 1;
    }
  }
  return crc;
}

void printHex(const uint8_t *d, int n) {
  for (int i = 0; i < n; i++) {
    if (d[i] < 0x10) Serial.print('0');
    Serial.print(d[i], HEX);
    if (i < n - 1) Serial.print('-');
  }
}

const char *ADD_4K7 = "  → 检查三根线；还不行就在 3V3 和黄线之间加一个 4.7kΩ 电阻。";

// ======================= 开机：读探头的“身份证”（ROM） =======================
void readRom() {
  Serial.println("---- 读探头 ROM（身份证号）----");
  if (!owReset()) {
    Serial.println("没找到探头：复位后没有人回答。");
    Serial.println(ADD_4K7);
    return;
  }
  owWrite(0x33);                   // 读 ROM（总线上只能有一个探头）
  uint8_t rom[8];
  for (int i = 0; i < 8; i++) rom[i] = owRead();
  Serial.print("ROM：");
  printHex(rom, 8);
  Serial.println();
  bool crcOk = crc8(rom, 7) == rom[7];
  Serial.print("  家族码 0x");
  Serial.print(rom[0], HEX);
  Serial.println(rom[0] == 0x28 ? "  = DS18B20，对" : "  ≠ 0x28，不是 DS18B20 或者读错了");
  Serial.println(crcOk ? "  ROM 校验（CRC）对" : "  ROM 校验（CRC）错：线不稳或上拉太弱");
  if (!crcOk) Serial.println(ADD_4K7);
}

// ======================= 读一次温度 =======================
// 返回 true = 读到可信的温度；false = 失败，why 里写原因
float lastGood = NAN;              // 上一次读成功的温度，判断 85.0 用

bool readTemp(float &t, const char *&why) {
  if (!owReset()) { why = "没找到探头（复位没人回答）"; return false; }
  owWrite(0xCC);                   // 跳过 ROM（只有一个探头）
  owWrite(0x44);                   // 开始转换
  uint32_t t0 = millis();
  while (!owReadBit()) {           // 转换中读到 0，转完读到 1（探头接了 3V3 供电时）
    if (millis() - t0 > 1000) { why = "转换超时（超过 1 秒没完成）"; return false; }
    delay(10);
  }
  if (!owReset()) { why = "没找到探头（复位没人回答）"; return false; }
  owWrite(0xCC);
  owWrite(0xBE);                   // 读暂存器 9 个字节
  uint8_t b[9];
  for (int i = 0; i < 9; i++) b[i] = owRead();

  bool allFF = true, all00 = true;
  for (int i = 0; i < 9; i++) { if (b[i] != 0xFF) allFF = false; if (b[i] != 0x00) all00 = false; }
  if (allFF) { why = "读到全是 FF（探头没回话，数据线可能断了）"; return false; }
  if (all00) { why = "读到全是 00（数据线可能碰到 GND）"; return false; }
  if (crc8(b, 8) != b[8]) { why = "CRC 校验错（线上有干扰或上拉太弱）"; return false; }

  int16_t raw = (int16_t)((b[1] << 8) | b[0]);
  t = raw / 16.0;                  // 12 位：每格 1/16 = 0.0625°C
  // 85.0 是上电默认值。但真的加热到 85°C 也会读到 85.0——
  // 所以只有“上一次读数离 85 很远”时才当成错误。
  if (raw == 0x0550 && (isnan(lastGood) || fabs(lastGood - 85.0) > 3.0)) {
    why = "读到 85.0（上电默认值 = 转换没真正完成：供电或上拉不够）";
    return false;
  }
  return true;
}

// ======================= 主程序 =======================
uint32_t startMs = 0;
float maxC = NAN;
uint32_t okCount = 0, failCount = 0;

void setup() {
  Serial.begin(115200);
  delay(1500);                     // 等电脑把串口打开
  pinMode(DQ, OUTPUT_OPEN_DRAIN | PULLUP);   // 开漏输出 + 内部上拉（Arduino-ESP32 2.0.17 支持这样组合）
  owRelease();
  Serial.println();
  Serial.println("==== DS18B20 台架测试 ====");
  Serial.println("黄线 → GPIO21，红线 → 3V3，黑线 → GND。输入 r 回车 = 计时和最高温度清零。");
  readRom();
  Serial.println("---- 开始测温，每 2 秒一行 ----");
  startMs = millis();
}

void loop() {
  // 串口输入 r：清零
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'r' || c == 'R') {
      startMs = millis();
      maxC = NAN;
      okCount = failCount = 0;
      Serial.println("---- 已清零：从 00:00 重新计时 ----");
    }
  }

  static uint32_t lastRun = 0;
  if (lastRun != 0 && millis() - lastRun < PERIOD_MS) return;
  lastRun = millis();

  uint32_t s = (millis() - startMs) / 1000;
  char clock[12];
  snprintf(clock, sizeof clock, "%02lu:%02lu", (unsigned long)(s / 60), (unsigned long)(s % 60));

  float t;
  const char *why = "";
  if (readTemp(t, why)) {
    okCount++;
    lastGood = t;
    if (isnan(maxC) || t > maxC) maxC = t;
    Serial.printf("%s  当前 %6.2f °C   最高 %6.2f °C", clock, t, maxC);
    if (failCount) Serial.printf("   （失败 %lu 次 / 成功 %lu 次）", (unsigned long)failCount, (unsigned long)okCount);
    Serial.println();
    if (t >= WARN_C) {
      Serial.println("!!!! 停：已到 110°C。探头上限 125°C，线缆密封可能更低——马上拔掉 PTC 的电 !!!!");
    }
  } else {
    failCount++;
    Serial.printf("%s  读失败：%s\n", clock, why);
    Serial.println(ADD_4K7);
  }
}
