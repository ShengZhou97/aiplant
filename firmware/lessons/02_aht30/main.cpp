// aiplant 固件 —— 第 2 课：扫描 I²C 总线，读箱内温湿度（AHT30）
//
// 不用任何外部库，只用 Arduino 自带的 Wire（I²C）。
// 每一步都照《AHT30 说明书》（ASAIR 奥松，2024 年 6 月，www.aosong.com）写，节号、表号写在注释里。
// （以前写的是 AHT20；实际买到的是 AHT30，2026-12-18 按 AHT30 说明书逐条改过。）
//
// 引脚来自 firmware/PINS.md：
//   I²C 总线 0（箱内）：GPIO8 = I2C0_SDA，GPIO9 = I2C0_SCL  → 箱内 AHT30
//   I²C 总线 1（控制盒）：GPIO10 = I2C1_SDA，GPIO11 = I2C1_SCL → 箱外 AHT30 0x38、TVOC 0x59、PCF8574 0x20
//
// 安全：这个程序不碰任何负载引脚。控制板上负载的栅极都有下拉电阻，
// ESP32 不管它们时，PTC、加热垫、泵都是关的（风扇反而是全速，也是安全的）。

#include <Arduino.h>
#include <Wire.h>

const int I2C0_SDA = 8;
const int I2C0_SCL = 9;
const int I2C1_SDA = 10;
const int I2C1_SCL = 11;

const uint8_t AHT30_ADDR = 0x38;   // 说明书图 18：写 0x70、读 0x71，去掉最后一位读写位 = 7 位地址 0x38

// ---------- 扫描：看看总线上有谁在 ----------
void scanBus(TwoWire &bus, const char *name) {
  Serial.print(name);
  Serial.print(" 上找到：");
  int found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    bus.beginTransmission(addr);          // 喊一声这个地址
    if (bus.endTransmission() == 0) {     // 0 = 有人回答（ACK）
      Serial.print(" 0x");
      Serial.print(addr, HEX);
      found++;
    }
  }
  if (found == 0) Serial.print(" 没有设备（线没接、没上拉，或者传感器没电）");
  Serial.println();
}

// ---------- CRC 校验：确认 6 个数据字节在线上没出错 ----------
// 说明书 5.2 第 3 步：初始值 0xFF，多项式 1 + x^4 + x^5 + x^8（写成 0x31），算前 6 个字节
uint8_t crc8(const uint8_t *data, int len) {
  uint8_t crc = 0xFF;
  for (int i = 0; i < len; i++) {
    crc ^= data[i];
    for (int b = 0; b < 8; b++) {
      crc = (crc & 0x80) ? (crc << 1) ^ 0x31 : (crc << 1);
    }
  }
  return crc;
}

// ---------- 读状态字 ----------
// 说明书图 18：读（0x71）回来的第一个字节就是状态字。只读 1 个字节也行
int aht30Status(TwoWire &bus) {
  if (bus.requestFrom(AHT30_ADDR, (uint8_t)1) != 1) return -1;   // 没人回答
  return bus.read();
}

// ---------- 测一次温湿度 ----------
// 成功返回 true，结果放进 temp 和 rh；失败返回 false
bool aht30Read(TwoWire &bus, float &temp, float &rh) {
  // 说明书 5.2 第 1 步：发 0xAC 触发测量，后面跟两个字节 0x33、0x00
  bus.beginTransmission(AHT30_ADDR);
  bus.write(0xAC);
  bus.write(0x33);
  bus.write(0x00);
  if (bus.endTransmission() != 0) return false;

  // 5.2 第 1 步：等 80ms 测量完成
  delay(80);

  uint8_t b[7];
  for (int tries = 0; tries < 5; tries++) {
    if (bus.requestFrom(AHT30_ADDR, (uint8_t)7) != 7) return false;
    for (int i = 0; i < 7; i++) b[i] = bus.read();
    if ((b[0] & 0x80) == 0) break;   // 表 9：Bit[7] = 0 表示测完了
    delay(10);                       // 还在忙，再等一会儿
    if (tries == 4) return false;
  }

  if (crc8(b, 6) != b[6]) return false;   // 校验不对：数据坏了，不用
  // 表 9：第 3 位“校准计算使能”、第 4 位“OTP 校准数据完好”，两个都要是 1，不然读数没校准
  if ((b[0] & 0x18) != 0x18) return false;

  // 把 20 位原始数拼出来。说明书图 18：湿度 [19:12][11:4][3:0]、温度 [19:16][15:8][7:0]，中间共用 b[3]。
  uint32_t rawRH = ((uint32_t)b[1] << 12) | ((uint32_t)b[2] << 4) | (b[3] >> 4);
  uint32_t rawT  = ((uint32_t)(b[3] & 0x0F) << 16) | ((uint32_t)b[4] << 8) | b[5];

  // 5.2 第 4 步换算公式：RH = S / 2^20 × 100%，T = S / 2^20 × 200 − 50
  rh   = rawRH * 100.0 / 1048576.0;
  temp = rawT  * 200.0 / 1048576.0 - 50.0;

  // 合理范围检查：工作温度 −40～120°C（说明书表 3），湿度 0～100%（表 1）
  if (temp < -40 || temp > 120 || rh < 0 || rh > 100) return false;
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(100);   // 说明书 5.2：上电后等 5ms 才能通信；这里多等一点，顺便等串口
  Serial.println("第 2 课：I²C 扫描 + AHT30");

  Wire.begin(I2C0_SDA, I2C0_SCL, 100000);    // 总线 0，100kHz
  Wire1.begin(I2C1_SDA, I2C1_SCL, 100000);   // 总线 1

  scanBus(Wire,  "总线 0（箱内，应有 0x38）");
  scanBus(Wire1, "总线 1（控制盒，应有 0x20 0x38 0x59）");

  // AHT30 不需要初始化（说明书 5.2 只有“测量 → 读 → 校验 → 换算”）。只看一眼状态字，方便到货排查
  int s = aht30Status(Wire);
  if (s < 0) {
    Serial.println("箱内 AHT30 没回答");
  } else {
    Serial.print("AHT30 状态字 0x");
    Serial.print(s, HEX);
    Serial.println((s & 0x18) == 0x18 ? "：已校准，正常" : "：第 3 或第 4 位是 0，读数不可信（表 9）");
  }
}

void loop() {
  float t, rh;
  if (aht30Read(Wire, t, rh)) {
    Serial.print("箱内 ");
    Serial.print(t, 1);       // 1 = 保留 1 位小数
    Serial.print("°C  ");
    Serial.print(rh, 1);
    Serial.println("%RH");
  } else {
    // 读失败不能当成“温度 0 度”！以后的固件里，读失败要关加热（安全规则）
    Serial.println("箱内温湿度读取失败");
  }
  delay(2000);   // 说明书 2.3：测量周期要大于 1 秒，不然传感器自己发热
}
