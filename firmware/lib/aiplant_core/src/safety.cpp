// aiplant 安全层：每条规则旁边写了需求编号（REQUIREMENTS.md）。
// 顺序很重要：先算出“有哪些故障”，再按故障关设备，最后限功率、管蜂鸣器。

#include "safety.h"
#include "aiplant_config.h"

static float clampPct(float p) { return p < 0 ? 0 : (p > 100 ? 100 : p); }

// 传感器读失败计时：第一次失败时记下时间，读成功就清掉（Q8、Q15）。
// 返回 true = 这一轮读数不能用；latch 置 true = 已经连续失败太久，要锁定
static bool trackFail(bool ok, uint32_t now, bool& failing, uint32_t& since, bool& latch) {
  if (ok) { failing = false; return false; }
  if (!failing) { failing = true; since = now; }
  if ((uint32_t)(now - since) >= cfg::SENSOR_FAIL_LATCH_MS) latch = true;
  return true;
}

uint32_t SafetyLayer::apply(const SafetyInputs& in, Outputs& out) {
  uint32_t active = 0;   // 这一轮“正在发生”的故障

  // ---------- 1. 先把百分比夹在 0–100，防止控制代码算出怪数 ----------
  out.ptc_pct = clampPct(out.ptc_pct);
  out.heater_pct = clampPct(out.heater_pct);
  out.lamp_pct = clampPct(out.lamp_pct);
  out.fan_circ_pct = clampPct(out.fan_circ_pct);
  out.fan_exh_pct = clampPct(out.fan_exh_pct);

  // ---------- 2. 传感器能不能信（S1）----------
  bool air_ok = in.air_ok && in.air_c >= cfg::AIR_T_VALID_MIN && in.air_c <= cfg::AIR_T_VALID_MAX;
  bool water_ok = in.water_ok && in.water_c >= cfg::WATER_T_VALID_MIN && in.water_c <= cfg::WATER_T_VALID_MAX;
  bool la = false, lw = false, le = false;
  if (trackFail(air_ok, in.now_ms, air_failing_, air_since_, la)) active |= F_AIR_SENSOR;
  if (trackFail(water_ok, in.now_ms, water_failing_, water_since_, lw)) active |= F_WATER_SENSOR;
  if (trackFail(in.expander_ok, in.now_ms, exp_failing_, exp_since_, le)) active |= F_EXPANDER;
  // 连续失败太久 → 锁定（要人复位）
  if (la) latched_ |= F_AIR_SENSOR;
  if (lw) latched_ |= F_WATER_SENSOR;
  if (le) latched_ |= F_EXPANDER;

  // ---------- 3. 超温（Q13 人定）----------
  if (air_ok && in.air_c > cfg::AIR_OVERTEMP_C) active |= F_AIR_OVERTEMP;
  if (water_ok && in.water_c > cfg::WATER_OVERTEMP_C) active |= F_WATER_OVERTEMP;

  // ---------- 4. 水：IO 扩展读不到时，按漏水 + 缺水处理（S6）----------
  bool exp_bad = !in.expander_ok;
  if (in.leak && in.leak_known && !exp_bad) active |= F_LEAK;   // 真的读到“漏水”才算故障（锁定）
  if (in.water_low && !exp_bad) active |= F_WATER_LOW;  // 同上
  // （扩展读不到时 F_EXPANDER 已经记下，下面按漏水 + 缺水一起关）

  // ---------- 5. 补水超时（S7）----------
  if (in.dir_refill && out.pump_on && in.pump_run_ms > cfg::TOPUP_TIMEOUT_MS) active |= F_PUMP_TIMEOUT;

  // ---------- 6. 循环风扇该转不转（S2）----------
  // 先按 PTC 的需要把风扇提起来：PTC 想开，风扇至少开 FAN_PCT_WITH_PTC
  if (out.ptc_pct > 0 && out.fan_circ_pct < cfg::FAN_PCT_WITH_PTC) out.fan_circ_pct = cfg::FAN_PCT_WITH_PTC;
  // 风扇只要开，就不能低于最低值（太低可能转不动，会误报停转）
  if (out.fan_circ_pct > 0 && out.fan_circ_pct < cfg::FAN_MIN_ON_PCT) out.fan_circ_pct = cfg::FAN_MIN_ON_PCT;
  bool fan_on = out.fan_circ_pct > 0;
  if (fan_on && !fan_was_on_) fan_on_since_ = in.now_ms;   // 刚开：记下时间，给它转起来的时间
  fan_was_on_ = fan_on;
  bool fan_spinning = in.fan_circ_rpm >= cfg::FAN_MIN_RPM;
  bool spinup_done = (uint32_t)(in.now_ms - fan_on_since_) >= cfg::FAN_SPINUP_MS;
  if (fan_on && spinup_done && !fan_spinning) active |= F_FAN_STOP;

  // ---------- 7. 记下锁定的故障 ----------
  latched_ |= (active & LATCHING);
  uint32_t faults = active | latched_;

  // ---------- 8. 按故障关设备（越危险越优先，下面每条都只会“关”，不会“开”）----------
  // S2：风扇没在转（包括还在转起来的那几秒）、或者风扇关着 → PTC 关
  if (!fan_on || !fan_spinning || (faults & F_FAN_STOP)) out.ptc_pct = 0;
  // S1：箱内温度读不到 → PTC 和加热垫都关（加热垫靠水温控制，但箱内读不到时也一起关，宁可保守）
  if (faults & F_AIR_SENSOR) { out.ptc_pct = 0; out.heater_pct = 0; }
  // S1：水温读不到 → 加热垫关
  if (faults & F_WATER_SENSOR) { out.heater_pct = 0; }
  // 超温 → 对应的加热关
  if (faults & F_AIR_OVERTEMP) { out.ptc_pct = 0; out.heater_pct = 0; }
  if (faults & F_WATER_OVERTEMP) { out.heater_pct = 0; }
  // S5：漏水 → 泵、气泵、加热垫关
  // 还没读到漏水模块（刚开机）→ 一样先关着，但不算故障：不锁定、不响，读到“没水”就放开
  if (!in.leak_known || (faults & (F_LEAK | F_EXPANDER))) { out.pump_on = false; out.air_pump_on = false; out.heater_pct = 0; }
  // S4：缺水 → 加热垫和气泵关
  if (faults & (F_WATER_LOW | F_EXPANDER)) { out.heater_pct = 0; out.air_pump_on = false; }
  // S7：补水超时 → 泵关
  if (faults & F_PUMP_TIMEOUT) out.pump_on = false;

  // ---------- 9. 泵的其他规矩（F14、F16、F17）----------
  if (in.dir_changed) out.pump_on = false;                                   // 方向开关一变，立刻停泵
  if (in.dir_refill && in.topup_ml_today >= cfg::TOPUP_MAX_ML_PER_DAY) out.pump_on = false;  // 每天最多 300 mL
  if (!in.dir_refill && !in.drain_confirmed) out.pump_on = false;            // 排水档：没确认不许抽

  // ---------- 10. CO₂ 过高（S11）：开排气扇，提示停止吹气 ----------
  if (in.co2_ok && in.co2_ppm > cfg::CO2_HIGH_PPM) {
    faults |= W_CO2_HIGH;
    if (out.fan_exh_pct < cfg::FAN_EXH_CO2_PCT) out.fan_exh_pct = cfg::FAN_EXH_CO2_PCT;
  }

  // ---------- 11. 总功率 ≤ 85W（S8）：先降加热垫（水温变化慢），再降 PTC（顺序：Q14 人定 2026-12-17）----------
  float fixed = cfg::P_BASE_W
              + out.lamp_pct / 100 * cfg::P_LAMP_W
              + (out.fan_circ_pct > 0 ? cfg::P_FAN_W : 0)
              + (out.fan_exh_pct > 0 ? cfg::P_FAN_W : 0)
              + (out.pump_on ? cfg::P_PUMP_W : 0)
              + (out.air_pump_on ? cfg::P_AIR_PUMP_W : 0);
  float heat = out.heater_pct / 100 * cfg::P_HEATER_W + out.ptc_pct / 100 * cfg::P_PTC_W;
  float over = fixed + heat - cfg::POWER_LIMIT_W;
  if (over > 0) {
    faults |= W_POWER_LIMITED;
    float heater_w = out.heater_pct / 100 * cfg::P_HEATER_W;
    float cut = over < heater_w ? over : heater_w;
    out.heater_pct -= cut / cfg::P_HEATER_W * 100;
    over -= cut;
    if (over > 0) {
      float ptc_w = out.ptc_pct / 100 * cfg::P_PTC_W;
      cut = over < ptc_w ? over : ptc_w;
      out.ptc_pct -= cut / cfg::P_PTC_W * 100;
    }
  }

  // ---------- 12. 蜂鸣器：有故障就响；静音键只管蜂鸣器（S13）----------
  out.buzzer_on = (faults & ALARMING) && !in.mute;

  return faults;
}

void SafetyLayer::reset() {
  latched_ = 0;
  air_failing_ = water_failing_ = exp_failing_ = false;   // 复位后重新计时
}

const char* SafetyLayer::name(uint32_t bit) {
  switch (bit) {
    case F_FAN_STOP:       return "循环风扇停转";
    case F_AIR_OVERTEMP:   return "箱内超温";
    case F_WATER_OVERTEMP: return "水温超温";
    case F_LEAK:           return "漏水";
    case F_PUMP_TIMEOUT:   return "补水超时";
    case F_AIR_SENSOR:     return "箱内温度读不到";
    case F_WATER_SENSOR:   return "水温读不到";
    case F_EXPANDER:       return "IO扩展读不到";
    case F_WATER_LOW:      return "缺水";
    case W_CO2_HIGH:       return "CO2过高-请停止吹气";
    case W_POWER_LIMITED:  return "功率限制中";
    default:               return "?";
  }
}
