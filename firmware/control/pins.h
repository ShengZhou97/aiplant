// 控制板引脚表 —— 只照 firmware/PINS.md 抄，别的地方不许直接写引脚号（REQUIREMENTS.md N7）。
// PINS.md 每一行都对过网表和 system.yaml。改板子时：先改 PINS.md，再改这里。

#pragma once

namespace pin {
// ---- 输出 ----
constexpr int PTC_EN     = 1;   // 暖风 PTC，高 = 加热。软启动、风扇联锁
constexpr int PUMP_EN    = 2;   // 蠕动泵，高 = 转（补水档时高水位浮球会在硬件上切断）
constexpr int LED_PWM    = 5;   // 灯，PWM 调光
constexpr int HEATER_EN  = 6;   // 加热垫，低频 PWM
constexpr int FAN_CIRC   = 7;   // 循环风扇 PWM，**反相**：GPIO 高 = 风扇停
constexpr int VIBRATE    = 12;  // 振动马达
constexpr int BUZZER     = 13;  // 蜂鸣器
constexpr int DISP_BL    = 42;  // 屏幕背光（实际焊线和 CS 对调了，2026-12-23 量出来的；板上网络名还是 DISP_CS）
constexpr int FAN_EXH    = 15;  // 排气风扇 PWM，**反相**
constexpr int AIR_PUMP   = 16;  // 气泵
constexpr int LEAK_PWR_N = 48;  // 漏水模块电源，**低 = 通电**，只在读数时短暂拉低

// ---- 输入 ----
constexpr int TOUCH         = 4;   // 营养液触摸电极
constexpr int WATER_HIGH    = 19;  // 读泵栅极：PUMP_EN 高却读到低 = 水满
constexpr int PUMP_DIR      = 20;  // 方向开关：0 = 补水档，1 = 排水档（内部上拉）
constexpr int FAN_CIRC_TACH = 39;  // 循环风扇转速

// ---- 总线 ----
constexpr int I2C0_SDA = 8,  I2C0_SCL = 9;    // 箱内温湿度
constexpr int I2C1_SDA = 10, I2C1_SCL = 11;   // 箱外温湿度 0x38、TVOC 0x59、PCF8574 0x20
// CO₂：名字按网络名（站在传感器那边起的）。注意别弄反：
constexpr int CO2_RX = 17;   // 网络 CO2_RX = 传感器的 RX → ESP32 从这里**发**（UART1 TX）
constexpr int CO2_TX = 18;   // 网络 CO2_TX = 传感器的 TX → ESP32 从这里**收**（UART1 RX）
constexpr int WATER_TEMP = 21;                // DS18B20 单总线
constexpr int DISP_SCK = 40, DISP_MOSI = 41, DISP_CS = 14, DISP_DC = 47;

// ---- PCF8574（I²C1，0x20）各口 ----
constexpr int EXP_ADDR = 0x20;
constexpr int EXP_WATER_LOW = 0;   // 低 = 有水；高 = 缺水或线断
constexpr int EXP_LEAK      = 1;   // 有效电平待查
constexpr int EXP_FAN_EXH_TACH = 2;
constexpr int EXP_BTN_PAGE  = 5;   // 按下 = 低
constexpr int EXP_BTN_MUTE  = 6;
constexpr int EXP_BTN_TALK  = 7;
}  // namespace pin
