// 安全层、植物时钟、录音闸门的自测程序（课程第 11、23 课）
//
// 不用接任何东西：烧进开发板或在 Wokwi 里跑，串口会打印每一项 PASS / FAIL，最后给总数。
// 每个测试对应 REQUIREMENTS.md 的一条需求，名字里写了编号。
// 以后改了安全层，先跑这个；全部 PASS 才能烧进真箱子。

#include <Arduino.h>
#include "test_m3m4.h"
#include "test_m5.h"
#include "test_m6.h"
#include "test_m7.h"
#include "test_m8.h"
#include "test_gaps.h"
#include "test_wav.h"
#include "test_beeper.h"
#include "test_buttons.h"
#include "safety.h"
#include "plant_clock.h"
#include "talk_gate.h"
#include "aiplant_config.h"

static int passed = 0, failed = 0;
static void check(const char* name, bool ok) {
  Serial.printf("%s  %s\n", ok ? "PASS" : "FAIL", name);
  (ok ? passed : failed)++;
}

// 一切正常时的输入
static SafetyInputs normal(uint32_t t) {
  SafetyInputs in;
  in.now_ms = t;
  in.air_ok = true; in.air_c = 21;
  in.water_ok = true; in.water_c = 21;
  in.fan_circ_rpm = 3000;
  in.expander_ok = true; in.water_low = false; in.leak = false; in.leak_known = true;
  in.co2_ok = true; in.co2_ppm = 600;
  in.dir_refill = true;
  return in;
}
// 控制代码“想要”的输出：加热全开、风扇开
static Outputs wantHeat() {
  Outputs o;
  o.ptc_pct = 100; o.heater_pct = 100; o.fan_circ_pct = 50; o.air_pump_on = true; o.lamp_pct = 0;
  return o;
}

// 让安全层先跑过风扇的“转起来”时间
static void warmUp(SafetyLayer& s, uint32_t& t) {
  for (int i = 0; i < 40; i++) { t += 100; SafetyInputs in = normal(t); Outputs o = wantHeat(); s.apply(in, o); }
}

static void testSafety() {
  uint32_t t = 0;
  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); Outputs o = wantHeat(); uint32_t f = s.apply(in, o);
    check("正常时 PTC 和加热垫可以开", o.ptc_pct > 0 && o.heater_pct > 0 && f == 0); }

  { SafetyLayer s; Outputs o = wantHeat(); SafetyInputs in = normal(0); in.fan_circ_rpm = 0; s.apply(in, o);
    check("S2 风扇还没转起来时 PTC 不开", o.ptc_pct == 0); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.fan_circ_rpm = 0; Outputs o = wantHeat();
    uint32_t f = s.apply(in, o);
    check("S2 风扇停转 → PTC 立刻关", o.ptc_pct == 0);
    check("S2 风扇停转 → 锁定故障", (f & F_FAN_STOP) && (s.latched() & F_FAN_STOP));
    in.fan_circ_rpm = 3000; o = wantHeat(); s.apply(in, o);
    check("S14 风扇恢复了也不自动恢复，PTC 仍关", o.ptc_pct == 0);
    s.reset(); o = wantHeat(); s.apply(in, o);
    check("S14 人复位后 PTC 可以开", o.ptc_pct > 0); }

  { SafetyLayer s; warmUp(s, t); Outputs o = wantHeat(); o.fan_circ_pct = 10; SafetyInputs in = normal(t); s.apply(in, o);
    check("PTC 开时风扇至少 FAN_PCT_WITH_PTC", o.fan_circ_pct >= cfg::FAN_PCT_WITH_PTC); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.air_ok = false; Outputs o = wantHeat(); uint32_t f = s.apply(in, o);
    check("S1 箱内温度读不到 → PTC 和加热垫关", o.ptc_pct == 0 && o.heater_pct == 0 && (f & F_AIR_SENSOR));
    check("Q8 读失败一次不锁定", !(s.latched() & F_AIR_SENSOR));
    in.air_ok = true; o = wantHeat(); f = s.apply(in, o);
    check("Q8 读数恢复 → 自动恢复", o.ptc_pct > 0 && !(f & F_AIR_SENSOR)); }

  { SafetyLayer s; warmUp(s, t); Outputs o; uint32_t t0 = t;
    // 主循环每 100ms 一轮：连续失败 9.9 秒还不锁定，满 10 秒才锁定（Q15）
    for (uint32_t dt = 0; dt < cfg::SENSOR_FAIL_LATCH_MS; dt += 100) {
      SafetyInputs in = normal(t0 + dt); in.air_ok = false; o = wantHeat(); s.apply(in, o);
    }
    check("Q15 连续读不到 9.9 秒 → 还没锁定", !(s.latched() & F_AIR_SENSOR));
    SafetyInputs in = normal(t0 + cfg::SENSOR_FAIL_LATCH_MS); in.air_ok = false; o = wantHeat(); s.apply(in, o);
    check("Q15 连续读不到 10 秒 → 锁定", s.latched() & F_AIR_SENSOR); }

  { SafetyLayer s; warmUp(s, t); Outputs o; uint32_t t0 = t;
    // 时好时坏：每 5 秒失败一阵，中间读成功过 → 计时重新开始，不锁定
    for (uint32_t dt = 0; dt < 30000; dt += 100) {
      SafetyInputs in = normal(t0 + dt); in.air_ok = (dt % 5000) == 0; o = wantHeat(); s.apply(in, o);
    }
    check("Q8 时好时坏（每 5 秒成功一次）→ 不锁定", !(s.latched() & F_AIR_SENSOR)); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.air_c = 999; Outputs o = wantHeat(); s.apply(in, o);
    check("S1 读数超出合理范围（999°C）→ 当作读不到", o.ptc_pct == 0 && o.heater_pct == 0); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.water_ok = false; Outputs o = wantHeat(); s.apply(in, o);
    check("S1 水温读不到 → 加热垫关", o.heater_pct == 0); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.air_c = cfg::AIR_OVERTEMP_C + 1; Outputs o = wantHeat(); uint32_t f = s.apply(in, o);
    check("超温 → 加热关并锁定", o.ptc_pct == 0 && o.heater_pct == 0 && (s.latched() & F_AIR_OVERTEMP) && f); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.leak = true; Outputs o = wantHeat(); o.pump_on = true;
    uint32_t f = s.apply(in, o);
    check("S5 漏水 → 泵、气泵、加热垫关，蜂鸣器响", !o.pump_on && !o.air_pump_on && o.heater_pct == 0 && o.buzzer_on && (f & F_LEAK)); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.leak = true; Outputs o = wantHeat(); s.apply(in, o);
    in.leak = false; o = wantHeat(); o.pump_on = true; s.apply(in, o);
    check("S5 真漏水后变干 → 还锁着，等人复位", (s.latched() & F_LEAK) && !o.pump_on && o.heater_pct == 0); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.leak = true; in.leak_known = false; Outputs o = wantHeat(); o.pump_on = true;
    uint32_t f = s.apply(in, o);
    check("S5 开机还没读到漏水 → 泵、气泵、加热垫先关", !o.pump_on && !o.air_pump_on && o.heater_pct == 0);
    check("S5 开机还没读到漏水 → 不报警、不锁定", !o.buzzer_on && !(f & F_LEAK) && !(s.latched() & F_LEAK));
    in.leak = false; in.leak_known = true; o = wantHeat(); f = s.apply(in, o);
    check("S5 读到没水 → 自动放开，不用复位", o.air_pump_on && o.heater_pct > 0 && f == 0); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.water_low = true; Outputs o = wantHeat(); uint32_t f = s.apply(in, o);
    check("S4 缺水 → 加热垫和气泵关", o.heater_pct == 0 && !o.air_pump_on && (f & F_WATER_LOW));
    check("S4 缺水不锁定（加水后自动恢复）", !(s.latched() & F_WATER_LOW)); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.expander_ok = false; in.leak = false; in.water_low = false;
    Outputs o = wantHeat(); o.pump_on = true; s.apply(in, o);
    check("S6 IO 扩展读不到 → 按漏水 + 缺水处理", !o.pump_on && !o.air_pump_on && o.heater_pct == 0); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.pump_run_ms = cfg::TOPUP_TIMEOUT_MS + 1; Outputs o; o.pump_on = true;
    uint32_t f = s.apply(in, o);
    check("S7 补水超时 → 停泵并锁定", !o.pump_on && (f & F_PUMP_TIMEOUT) && (s.latched() & F_PUMP_TIMEOUT)); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.topup_ml_today = cfg::TOPUP_MAX_ML_PER_DAY; Outputs o; o.pump_on = true; s.apply(in, o);
    check("F14 今天已补满 300 mL → 不再补", !o.pump_on); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.dir_changed = true; Outputs o; o.pump_on = true; s.apply(in, o);
    check("F17 方向开关一变 → 立刻停泵", !o.pump_on); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.dir_refill = false; Outputs o; o.pump_on = true; s.apply(in, o);
    check("F16 排水档没确认 → 不许抽", !o.pump_on);
    in.drain_confirmed = true; o = Outputs(); o.pump_on = true; s.apply(in, o);
    check("F16 排水档确认后 → 可以抽", o.pump_on); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.co2_ppm = 1600; Outputs o = wantHeat(); uint32_t f = s.apply(in, o);
    check("S11 CO2 > 1500 → 开排气扇、提示", o.fan_exh_pct >= cfg::FAN_EXH_CO2_PCT && (f & W_CO2_HIGH));
    check("S11 CO2 提示不让蜂鸣器响", !o.buzzer_on); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); Outputs o = wantHeat(); o.lamp_pct = 100; o.pump_on = true;
    uint32_t f = s.apply(in, o);
    float total = cfg::P_BASE_W + o.lamp_pct / 100 * cfg::P_LAMP_W + cfg::P_FAN_W + cfg::P_PUMP_W + cfg::P_AIR_PUMP_W
                + o.heater_pct / 100 * cfg::P_HEATER_W + o.ptc_pct / 100 * cfg::P_PTC_W;
    check("S8 全开时总功率被压到 85W 以内", total <= cfg::POWER_LIMIT_W + 0.01f && (f & W_POWER_LIMITED));
    check("S8 先降加热垫，再降 PTC", o.heater_pct < 100); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); in.leak = true; in.mute = true; Outputs o = wantHeat(); o.pump_on = true; s.apply(in, o);
    check("S13 静音：蜂鸣器不响", !o.buzzer_on);
    check("S13 静音：安全动作照样执行", !o.pump_on && o.heater_pct == 0); }

  { SafetyLayer s; SafetyInputs in;   // 什么都没填（默认值）
    Outputs o = wantHeat(); o.pump_on = true; s.apply(in, o);
    check("默认输入（忘了填）→ 落在关的一边", o.ptc_pct == 0 && o.heater_pct == 0 && !o.pump_on); }

  { SafetyLayer s; warmUp(s, t); SafetyInputs in = normal(t); Outputs o = wantHeat(); o.ptc_pct = 250; o.heater_pct = -20; s.apply(in, o);
    check("怪数被夹到 0–100", o.ptc_pct <= 100 && o.heater_pct >= 0); }
}

static void testClock() {
  check("F6 6:00 开 16 小时：7:00 亮", isLightOn(7 * 60, 360, 960));
  check("F6 6:00 开 16 小时：22:00 暗", !isLightOn(22 * 60, 360, 960));
  check("F6 6:00 开 16 小时：5:59 暗", !isLightOn(5 * 60 + 59, 360, 960));
  check("F6 跨半夜：20:00 开 12 小时，2:00 亮", isLightOn(2 * 60, 20 * 60, 720));

  { PlantClock c; c.startUnknown(0, 360);
    check("Q12② 时间未知：开机就当 6:00（先亮）", c.minuteOfDay(0) == 360 && c.mode() == PlantClock::UNKNOWN);
    uint32_t t = 16UL * 3600000UL;
    check("Q12② 开机 16 小时后 = 22:00（开始暗）", c.minuteOfDay(t) == 22 * 60); }

  { PlantClock c; c.restore(0, 600, PlantClock::SYNCED);
    check("Q12① 软重启：接着用 10:00，模式=估计", c.minuteOfDay(0) == 600 && c.mode() == PlantClock::ESTIMATED); }

  { PlantClock c; c.startUnknown(0, 360);
    c.sync(0, 360 + 120);   // 真实时间比植物时间晚 2 小时
    check("Q12③ 对时后不跳：立刻还是 6:00", c.minuteOfDay(0) == 360 && c.mode() == PlantClock::SYNCED);
    uint32_t t = 3600000UL;  // 过 1 小时
    check("Q12③ 1 小时后：走了 60 分钟 + 挪了 10 分钟", c.minuteOfDay(t) == 360 + 60 + 10);
    t = 13UL * 3600000UL;   // 120 分钟差，12 小时挪完
    check("Q12③ 13 小时后已经对齐", c.minuteOfDay(t) == (360 + 120 + 13 * 60) % 1440); }

  { PlantClock c; c.startUnknown(0, 0);
    uint32_t t = 0xFFFFFFFFUL - 1000;  // millis() 快要绕回 0
    c.minuteOfDay(t);
    uint16_t before = c.minuteOfDay(t);
    uint16_t after = c.minuteOfDay(t + 61000);   // 绕回 0 之后
    check("millis 绕回 0 时时钟照常走", (after - before + 1440) % 1440 == 1); }
}

static void testTalk() {
  TalkGate g;
  check("S20 默认不听", !g.update(0, true, cfg::TALK_MAX_MS));
  g.start(0);
  check("F41 收到开始 → 听", g.update(1000, true, cfg::TALK_MAX_MS));
  check("S21 超过 30 秒自动停", !g.update(cfg::TALK_MAX_MS, true, cfg::TALK_MAX_MS));
  g.start(0);
  check("S22 掉线 → 停", !g.update(1000, false, cfg::TALK_MAX_MS));
  check("S22 重新连上也不会自己开始", !g.update(2000, true, cfg::TALK_MAX_MS));
  g.start(0); g.stop();
  check("F41 收到停止 → 停", !g.update(500, true, cfg::TALK_MAX_MS));
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== aiplant 自测 ===");
  testSafety();
  testClock();
  testTalk();
  testProto();
  testInputs();
  testClimate();
  testRecipe();
  testController();
  testMqtt();
  testJson();
  testMessages();
  testMood();
  testCare();
  testPhoto();
  testLink();
  testOtaGuard();
  testHeadline();
  testDate();
  testCareMore();
  testScheduleNote();
  testWav();
  testBeeperWith(check);
  testButtonsWith(check);
  Serial.printf("\n结果：%d 项通过，%d 项失败 %s\n", passed, failed, failed ? "❌" : "✅ 全部通过");
}

void loop() {}
