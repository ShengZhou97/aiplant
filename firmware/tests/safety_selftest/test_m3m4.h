// M3（传感器协议、输入逻辑）和 M4（PI、防雾、配方、控制器）的测试。
// 由 main.cpp 包含；check() 在 main.cpp 里。
// 期望值尽量用“外面来的数”：手册例子、标准校验值、docs 里的例题，而不是拿被测代码自己算。

#pragma once
#include "sensor_proto.h"
#include "input_logic.h"
#include "climate.h"
#include "pi_ctrl.h"
#include "recipe.h"
#include "controller.h"
#include <math.h>

static void check(const char* name, bool ok);

static void testProto() {
  using namespace proto;
  const uint8_t s123[] = {'1','2','3','4','5','6','7','8','9'};
  check("CRC-8/0x31 标准校验值 \"123456789\" = 0xF7", crc8_31(s123, 9) == 0xF7);
  const uint8_t beef[] = {0xBE, 0xEF};
  check("CRC-8/0x31 Sensirion 手册例子 BEEF = 0x92", crc8_31(beef, 2) == 0x92);
  check("CRC-8/Maxim 标准校验值 \"123456789\" = 0xA1", crc8_maxim(s123, 9) == 0xA1);

  // AHT30：湿度原始值 0x80000（=50%），温度原始值 0x60000（=25°C）。状态 0x18 = 已校准 + 校准数据完好（表 9）
  uint8_t a[7] = {0x18, 0x80, 0x00, 0x06, 0x00, 0x00, 0};
  a[6] = crc8_31(a, 6);
  float t, rh;
  check("AHT30 解析：50%、25°C", aht30Parse(a, t, rh) && fabsf(rh - 50) < 0.01f && fabsf(t - 25) < 0.01f);
  a[6] ^= 1;
  check("AHT30 CRC 错 → 不要", !aht30Parse(a, t, rh));
  a[6] ^= 1; a[0] |= 0x80; a[6] = crc8_31(a, 6);
  check("AHT30 还在忙 → 不要", !aht30Parse(a, t, rh));
  a[0] = 0x10; a[6] = crc8_31(a, 6);
  check("AHT30 第 3 位 0（没校准的原始数）→ 不要（表 9）", !aht30Parse(a, t, rh));
  a[0] = 0x08; a[6] = crc8_31(a, 6);
  check("AHT30 第 4 位 0（校准数据坏了）→ 不要（表 9）", !aht30Parse(a, t, rh));
  // 说明书 5.2 的例子：ST = 0x2FFAB = 196523 → 196523/1048576×200−50 = −12.516°C（说明书写成约 −12.5）
  uint8_t e[7] = {0x18, 0x80, 0x00, 0x02, 0xFF, 0xAB, 0};
  e[6] = crc8_31(e, 6);
  check("AHT30 说明书例子：0x2FFAB ≈ −12.5°C", aht30Parse(e, t, rh) && fabsf(t + 12.516f) < 0.001f);

  // DS18B20：手册表 1，+25.0625°C = 0x0191
  uint8_t d[9] = {0x91, 0x01, 0x4B, 0x46, 0x7F, 0xFF, 0x0F, 0x10, 0};
  d[8] = crc8_maxim(d, 8);
  check("DS18B20 解析：25.0625°C（手册表 1）", ds18b20Parse(d, t) && fabsf(t - 25.0625f) < 0.001f);
  uint8_t d85[9] = {0x50, 0x05, 0x4B, 0x46, 0x7F, 0xFF, 0x0F, 0x10, 0};
  d85[8] = crc8_maxim(d85, 8);
  check("DS18B20 上电默认 85°C → 不要", !ds18b20Parse(d85, t));
  uint8_t dff[9]; for (int i = 0; i < 9; i++) dff[i] = 0xFF;
  check("DS18B20 线断（全 FF）→ 不要", !ds18b20Parse(dff, t));

  // MH-Z19C：读浓度命令 FF 01 86 00 00 00 00 00 79；关 ABC 命令最后一字节 86（说明书）
  uint8_t c[9];
  mhz19Command(MHZ_READ, 0, c);
  check("MH-Z19C 读命令 = FF 01 86 … 79", c[0] == 0xFF && c[1] == 0x01 && c[2] == 0x86 && c[8] == 0x79);
  mhz19Command(MHZ_ABC, 0, c);
  check("MH-Z19C 关 ABC 命令 = FF 01 79 00 … 86", c[2] == 0x79 && c[3] == 0x00 && c[8] == 0x86);
  uint8_t resp[9] = {0xFF, 0x86, 0x02, 0x58, 0, 0, 0, 0, 0};
  resp[8] = mhz19Checksum(resp);
  int ppm = 0;
  check("MH-Z19C 回复 02 58 = 600 ppm", mhz19Parse(resp, ppm) && ppm == 600);
  resp[8]++;
  check("MH-Z19C 校验和错 → 不要", !mhz19Parse(resp, ppm));

  // SGP41：默认补偿 50%RH、25°C → 80 00 A2 66 66 93（Sensirion 手册例子）
  uint8_t g[8];
  sgp41Command(SGP41_MEASURE_RAW, 50, 25, g);
  check("SGP41 命令 26 19 + 默认补偿 80 00 A2 66 66 93",
        g[0] == 0x26 && g[1] == 0x19 && g[2] == 0x80 && g[3] == 0x00 && g[4] == 0xA2 && g[5] == 0x66 && g[6] == 0x66 && g[7] == 0x93);
  uint8_t gr[6] = {0x80, 0x00, 0xA2, 0x66, 0x66, 0x93};
  uint16_t voc, nox;
  check("SGP41 回复解析", sgp41Parse(gr, 6, voc, nox) && voc == 0x8000 && nox == 0x6666);

  check("转速：0.5 秒 100 个脉冲、每转 2 个 = 6000 rpm", fanRpm(100, 500, 2) == 6000);
}

static void testInputs() {
  Debouncer b;
  b.update(true, 0); b.update(false, 5); b.update(true, 10);   // 弹跳
  check("防抖：弹跳期间不算按下", !b.update(true, 20));
  check("防抖：稳定 30ms 后算按下", b.update(true, 41) && b.takePressed() && !b.takePressed());

  TouchDetector td;
  for (int i = 0; i < 50; i++) td.update(1000);
  check("触摸：平稳时不算摸", !td.touched());
  check("触摸：突然变大 10% → 摸了", td.update(1100) && td.events() == 1);
  check("触摸：回到原值 → 松开", !td.update(1000));

  ActivityDetector act(2000);
  bool lvl = false; bool spinning = false;
  for (uint32_t t = 0; t < 3000; t += 100) { lvl = !lvl; spinning = act.update(lvl, t); }
  check("排气扇转速线一直变 → 在转", spinning);
  for (uint32_t t = 3000; t < 6000; t += 100) spinning = act.update(lvl, t);
  check("转速线 2 秒不变 → 停了", !spinning);
}

static void testClimate() {
  check("露点：22°C 70% = 16.3°C（review-physics.md §4.3 例题）", fabsf(climate::dewPointC(22, 70) - 16.3f) < 0.1f);
  check("内壁：22°C、室外 10°C = 18.1°C（§4.2 例题）", fabsf(climate::wallC(22, 10) - 18.1f) < 0.1f);
  check("防雾上限：22°C、室外 10°C ≈ 74%（§4.4 表）", fabsf(climate::fogLimitRh(22, 10) - 74) < 1.0f);
  check("防雾上限：室外更冷 → 上限更低", climate::fogLimitRh(22, 0) < climate::fogLimitRh(22, 10));

  PiCtrl pi(25, 600);
  float o = 0;
  for (int i = 0; i < 36000; i++) o = pi.update(22, 10, 0.1f);   // 差 12°C 持续 1 小时
  check("PI：一直差很多 → 输出顶在 100", o == 100);
  check("PI：防积分饱和，积分项不超过 100", pi.integral() <= 100);
  o = pi.update(22, 23, 0.1f);
  check("PI：超过目标 1°C 立刻降下来（不会因为积分太大继续加热）", o < 100);
  PiCtrl pi2(25, 600);
  check("PI：比目标高 → 不加热", pi2.update(22, 25, 0.1f) == 0);
}

static void testRecipe() {
  Recipe r;
  check("配方：默认值合格", validateRecipe(r)[0] == 0);
  r.light_duration_min = 24 * 60;
  check("配方：24 小时开灯被拒（F6）", validateRecipe(r)[0] != 0);
  r = Recipe(); r.air_day_c = 72;   // 有人填了华氏度
  check("配方：白天 72 度（华氏度？）被拒", validateRecipe(r)[0] != 0);
  r = Recipe(); r.rh_max_pct = 90;
  check("配方：湿度上限 90% 被拒（Q3 最高 80%）", validateRecipe(r)[0] != 0);
}

// 一切正常的读数
static Readings okReadings() {
  Readings r;
  r.air_in_ok = r.air_out_ok = r.water_ok = r.co2_ok = r.expander_ok = true;
  r.air_in_c = 22; r.rh_in = 60; r.air_out_c = 20; r.water_c = 21; r.co2_ppm = 600;
  r.leak = false; r.water_low = false; r.dir_refill = true; r.fan_circ_rpm = 3000;
  return r;
}

static void testController() {
  Outputs o;
  { Controller c; Readings r = okReadings();
    c.step(r, 5 * 60 + 59, 0, o);
    uint32_t ev = c.step(r, 6 * 60, 100, o);
    check("控制：6:00 开灯并发“早上好”事件", o.lamp_pct > 0 && (ev & Controller::EV_LIGHT_ON));
    check("控制：白天目标 22°C", c.airTarget() == cfg::AIR_DAY_C);
    ev = c.step(r, 22 * 60, 200, o);
    check("控制：22:00 关灯、夜间目标 16°C", o.lamp_pct == 0 && (ev & Controller::EV_LIGHT_OFF) && c.airTarget() == cfg::AIR_NIGHT_C); }

  { Controller c; Readings r = okReadings(); r.air_in_c = 18;
    c.step(r, 8 * 60, 0, o); c.step(r, 8 * 60, 100, o);
    check("控制：冷了 → PTC 开", o.ptc_pct > 0);
    r.air_in_c = 26; c.step(r, 8 * 60, 200, o);
    check("控制：热了 4°C → PTC 关、排气扇全开", o.ptc_pct == 0 && o.fan_exh_pct == 100); }

  { Controller c; Readings r = okReadings(); r.air_in_c = 22; r.air_out_c = 10; r.rh_in = 78;
    c.step(r, 8 * 60, 0, o);
    check("控制：湿度超过防雾上限（约 74%）→ 开排气扇", o.fan_exh_pct > 0 && c.rhLimit() < 75); }

  { Controller c; Readings r = okReadings();
    c.step(r, 11 * 60 + 59, 0, o);
    check("控制：12:00 前不补水", !o.pump_on);
    c.step(r, 12 * 60, 100, o);
    check("控制：12:00 开始补水（F15，Q5）", o.pump_on && c.water() == Controller::Water::TOPUP);
    uint32_t t = 100, ev = 0;
    for (int i = 0; i < 300; i++) { t += 100; ev = c.step(r, 12 * 60, t, o); }   // 转 30 秒
    r.water_full = true; t += 100; ev = c.step(r, 12 * 60, t, o);
    check("控制：浮球断开（水满）→ 停泵、发完成事件", !o.pump_on && (ev & Controller::EV_TOPUP_DONE));
    check("控制：30 秒约补了 112 mL（225 mL/min）", fabsf(c.topupMlToday() - 112.5f) < 3);
    r.water_full = false;
    for (int i = 0; i < 50; i++) { t += 100; c.step(r, 12 * 60 + 1, t, o); }
    check("控制：一天只自动补一次", !o.pump_on); }

  { Controller c; Readings r = okReadings();
    c.step(r, 12 * 60, 0, o);
    uint32_t t = 0;
    for (int i = 0; i < 2000 && o.pump_on; i++) { t += 100; c.step(r, 12 * 60, t, o); }
    // 浮球一直不断：300 mL ÷ 225 mL/min = 80 秒，比 2 分钟超时先到
    check("控制：浮球一直不断 → 补到 300 mL（约 80 秒）就停（F14）",
          !o.pump_on && t > 79000 && t < 81000 && fabsf(c.topupMlToday() - cfg::TOPUP_MAX_ML_PER_DAY) < 1); }

  { Controller c; Readings r = okReadings(); r.dir_refill = false;
    c.step(r, 8 * 60, 0, o);
    check("控制：排水档没确认 → 泵不转", !o.pump_on);
    check("控制：确认排水", c.startDrain(r));
    c.step(r, 8 * 60, 100, o);
    check("控制：排水先灌管（泵转、加热和气泵关，F16）", o.pump_on && o.heater_pct == 0 && !o.air_pump_on);
    uint32_t t = 100;
    for (int i = 0; i < 60; i++) { t += 100; c.step(r, 8 * 60, t, o); }
    check("控制：灌管 5 秒后进入排水", c.water() == Controller::Water::DRAIN_RUN);
    r.water_low = true;
    t += 100; c.step(r, 8 * 60, t, o);
    check("控制：到低水位后再抽一会儿", c.water() == Controller::Water::DRAIN_EXTRA && o.pump_on);
    for (int i = 0; i < 110; i++) { t += 100; c.step(r, 8 * 60, t, o); }
    check("控制：收尾结束 → 停泵", !o.pump_on && c.water() == Controller::Water::IDLE); }

  { Controller c; Readings r = okReadings(); r.dir_refill = false;
    c.step(r, 8 * 60, 0, o); c.startDrain(r); c.step(r, 8 * 60, 100, o);
    r.dir_refill = true; c.step(r, 8 * 60, 200, o);
    SafetyInputs si; c.fillSafety(si);
    check("控制：排水中拨方向开关 → 停泵（F17）", !o.pump_on && c.water() == Controller::Water::IDLE && si.dir_changed); }

  { Controller c; Readings r = okReadings();
    c.step(r, 12 * 60, 0, o);
    check("控制：没标开花 → 不振动（Q7）", !o.vibrate_on);
    Controller c2; c2.recipe.flowering = true;
    uint32_t ev = c2.step(r, 12 * 60, 0, o);
    check("控制：标了开花、12:00 → 振动", o.vibrate_on && (ev & Controller::EV_VIBRATED));
    c2.step(r, 12 * 60, 4000, o);
    check("控制：振 3 秒就停", !o.vibrate_on); }

  { Controller c; Readings r = okReadings(); r.air_in_ok = false; r.water_ok = false;
    c.step(r, 8 * 60, 0, o);
    check("控制：传感器读不到 → 不加热（安全层之外的第二道）", o.ptc_pct == 0 && o.heater_pct == 0); }
}
