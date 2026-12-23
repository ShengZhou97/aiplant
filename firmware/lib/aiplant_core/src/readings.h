// 所有传感器读数放在一个“盒子”里（M3）。
// 驱动（control/sensors.cpp）负责填，控制、安全层、屏幕、MQTT 只读它。
// 每个读数都带一个 ok：读失败、读数太旧、还在预热 → ok = false。

#pragma once
#include <stdint.h>

struct Readings {
  // 温湿度
  bool  air_in_ok = false;  float air_in_c = 0,  rh_in = 0;   // 箱内 AHT30（I²C0）
  bool  air_out_ok = false; float air_out_c = 0, rh_out = 0;  // 箱外 AHT30（I²C1），也就是“你那边”
  bool  water_ok = false;   float water_c = 0;                // DS18B20
  // 空气
  bool  co2_ok = false;     float co2_ppm = 0;                // MH-Z19C（预热完才 ok）
  bool  voc_ok = false;     uint16_t sraw_voc = 0, sraw_nox = 0;  // SGP41 原始值（指数由电脑算，见 MESSAGES.md）
  // IO 扩展
  bool  expander_ok = false;
  bool  water_low = true;   // 不知道 = 按缺水
  bool  leak = true;        // 不知道 = 按漏水
  bool  leak_known = false; // 真正读到过漏水模块没有（开机头半秒、IO 扩展刚恢复时是 false）
  bool  btn_page = false, btn_mute = false, btn_talk = false;   // 防抖后的“按着没有”
  // 风扇
  int   fan_circ_rpm = 0;
  bool  fan_exh_spinning = false;
  // 水路
  bool  dir_refill = false;    // 方向开关在补水档
  bool  water_full = false;    // 泵开着、却读到浮球断开 = 水满（F18）
  // 触摸
  uint32_t touch_raw = 0;
  bool  touched = false;
};
