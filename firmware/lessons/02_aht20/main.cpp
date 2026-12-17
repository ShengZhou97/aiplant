// aiplant 固件 —— 第 2 课：扫描 I²C 总线，读箱内温湿度（AHT20）
//
// 不用任何外部库，只用 Arduino 自带的 Wire（I²C）。
// 每一步都照 AHT20 数据手册 V1.0（2021 年 5 月，aosong.com）写，节号写在注释里：
//   https://asairsensors.com/wp-content/uploads/2021/09/Data-Sheet-AHT20-Humidity-and-Temperature-Sensor-ASAIR-V1.0.03.pdf
//
// 引脚来自 firmware/PINS.md：
//   I²C 总线 0（箱内）：GPIO8 = I2C0_SDA，GPIO9 = I2C0_SCL  → 箱内 AHT20
//   I²C 总线 1（控制盒）：GPIO10 = I2C1_SDA，GPIO11 = I2C1_SCL → 箱外 AHT20 0x38、TVOC 0x59、PCF8574 0x20
//
// 安全：这个程序不碰任何负载引脚。控制板上负载的栅极都有下拉电阻，
// ESP32 不管它们时，PTC、加热垫、泵都是关的（风扇反而是全速，也是安全的）。

#include <Arduino.h>
#include <Wire.h>

const int I2C0_SDA = 8;
const int I2C0_SCL = 9;
const int I2C1_SDA = 10;
const int I2C1_SCL = 11;

const uint8_t AHT20_ADDR = 0x38;   // 数据手册 §7.3：7 位地址 0x38，不能改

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
// 数据手册 §7.4 第 4 步：初始值 0xFF，多项式 1 + x^4 + x^5 + x^8（写成 0x31）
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
// 数据手册 §7.4 第 1 步：发 0x71，读回 1 个字节
int aht20Status(TwoWire &bus) {
  bus.beginTransmission(AHT20_ADDR);
  bus.write(0x71);
  if (bus.endTransmission() != 0) return -1;         // 没人回答
  if (bus.requestFrom(AHT20_ADDR, (uint8_t)1) != 1) return -1;
  return bus.read();
}

// ---------- 测一次温湿度 ----------
// 成功返回 true，结果放进 temp 和 rh；失败返回 false
bool aht20Read(TwoWire &bus, float &temp, float &rh) {
  // §7.4 第 2 步：发 0xAC 触发测量，后面跟两个参数字节 0x33、0x00
  bus.beginTransmission(AHT20_ADDR);
  bus.write(0xAC);
  bus.write(0x33);
  bus.write(0x00);
  if (bus.endTransmission() != 0) return false;

  // §7.4 第 3 步：等 80ms 测量完成
  delay(80);

  uint8_t b[7];
  for (int tries = 0; tries < 5; tries++) {
    if (bus.requestFrom(AHT20_ADDR, (uint8_t)7) != 7) return false;
    for (int i = 0; i < 7; i++) b[i] = bus.read();
    if ((b[0] & 0x80) == 0) break;   // 表 9：Bit[7] = 0 表示测完了
    delay(10);                       // 还在忙，再等一会儿
    if (tries == 4) return false;
  }

  if (crc8(b, 6) != b[6]) return false;   // 校验不对：数据坏了，不用

  // 把 20 位原始数拼出来。b[1..5] 里先是湿度 20 位、再是温度 20 位，中间共用 b[3]。
  // 这个排法在手册第 13 页的图里，图上的字我没法直接读出来，是按常见驱动的写法写的：
  // 到货后读数在合理范围（室温约 15–30°C、湿度 20–80%）就说明对了。
  uint32_t rawRH = ((uint32_t)b[1] << 12) | ((uint32_t)b[2] << 4) | (b[3] >> 4);
  uint32_t rawT  = ((uint32_t)(b[3] & 0x0F) << 16) | ((uint32_t)b[4] << 8) | b[5];

  // §8.1、§8.2 换算公式：RH = S / 2^20 × 100%，T = S / 2^20 × 200 − 50
  rh   = rawRH * 100.0 / 1048576.0;
  temp = rawT  * 200.0 / 1048576.0 - 50.0;

  // 合理范围检查：工作温度 −40–85°C（library/modules/sensor/aht20.yaml）
  if (temp < -40 || temp > 85 || rh < 0 || rh > 100) return false;
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(100);   // §7.1：上电后至少等 100ms，传感器才能接收命令
  Serial.println("第 2 课：I²C 扫描 + AHT20");

  Wire.begin(I2C0_SDA, I2C0_SCL, 100000);    // 总线 0，100kHz
  Wire1.begin(I2C1_SDA, I2C1_SCL, 100000);   // 总线 1

  scanBus(Wire,  "总线 0（箱内，应有 0x38）");
  scanBus(Wire1, "总线 1（控制盒，应有 0x20 0x38 0x59）");

  int s = aht20Status(Wire);
  if (s < 0) {
    Serial.println("箱内 AHT20 没回答");
  } else if ((s & 0x18) != 0x18) {
    // §7.4 第 1 步：状态字 & 0x18 不等于 0x18 时要初始化 0x1B、0x1C、0x1E 寄存器，
    // 但手册只说“见官网例程”，没写具体怎么做 —— 待查，先只提示
    Serial.print("AHT20 状态字 0x");
    Serial.print(s, HEX);
    Serial.println("：需要初始化寄存器（做法待查），读数可能不准");
  }
}

void loop() {
  float t, rh;
  if (aht20Read(Wire, t, rh)) {
    Serial.print("箱内 ");
    Serial.print(t, 1);       // 1 = 保留 1 位小数
    Serial.print("°C  ");
    Serial.print(rh, 1);
    Serial.println("%RH");
  } else {
    // 读失败不能当成“温度 0 度”！以后的固件里，读失败要关加热（安全规则）
    Serial.println("箱内温湿度读取失败");
  }
  delay(2000);
}
