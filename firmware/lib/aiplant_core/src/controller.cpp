#include "controller.h"
#include "plant_clock.h"
#include "climate.h"

static float clamp100(float v) { return v < 0 ? 0 : (v > 100 ? 100 : v); }

bool Controller::startDrain(const Readings& r) {
  if (r.dir_refill || water_ != Water::IDLE) return false;   // 只能在排水档、而且没在干别的
  water_ = Water::DRAIN_PRIME;
  water_since_ = last_ms_;
  return true;
}

void Controller::fillSafety(SafetyInputs& in) const {
  in.dir_changed = dir_changed_;
  in.drain_confirmed = isDraining();
  in.pump_run_ms = water_ == Water::TOPUP ? last_ms_ - water_since_ : 0;
  in.topup_ml_today = ml_today_;
}

uint32_t Controller::step(const Readings& r, uint16_t minute, uint32_t now, Outputs& out) {
  uint32_t ev = EV_NONE;
  float dt = started_ ? (now - last_ms_) / 1000.0f : 0;
  bool first = !started_;
  started_ = true;
  last_ms_ = now;
  out = Outputs();   // 从“全关”开始填：忘了填的就是关的

  // ---------- 过了半夜：每天的计数清零 ----------
  if (last_minute_ >= 0 && minute < last_minute_ && last_minute_ - minute > 720) {
    ml_today_ = 0; topup_done_today_ = false; vibrated_today_ = false;
  }
  last_minute_ = minute;

  // ---------- 灯（F6、F8）----------
  bool on = isLightOn(minute, recipe.light_on_min, recipe.light_duration_min);
  if (!first && on != light_on_) ev |= on ? EV_LIGHT_ON : EV_LIGHT_OFF;
  light_on_ = on;
  out.lamp_pct = on ? recipe.lamp_pct : 0;

  // ---------- 空气温度（F1、F2）：PI → PTC ----------
  air_target_ = on ? recipe.air_day_c : recipe.air_night_c;
  if (r.air_in_ok) out.ptc_pct = air_pi_.update(air_target_, r.air_in_c, dt);

  // ---------- 降温和除湿（F1、F9、F10）：排气扇 ----------
  float exh = 0;
  if (r.air_in_ok) {
    float over = r.air_in_c - air_target_;
    if (over > cfg::COOL_START_C)
      exh = clamp100((over - cfg::COOL_START_C) / (cfg::COOL_FULL_C - cfg::COOL_START_C) * 100);
    rh_limit_ = recipe.rh_max_pct;
    if (r.air_out_ok) {
      float fog = climate::fogLimitRh(r.air_in_c, r.air_out_c);
      if (fog < rh_limit_) rh_limit_ = fog;
    }
    if (r.rh_in > rh_limit_) {
      float h = clamp100((r.rh_in - rh_limit_) / cfg::RH_EXH_BAND * 100);
      if (h > exh) exh = h;
    }
    // 太干只报警（Q3：没有加湿器）
    if (r.rh_in < recipe.rh_alarm_low_pct && !rh_low_reported_) { ev |= EV_RH_LOW; rh_low_reported_ = true; }
    if (r.rh_in > recipe.rh_alarm_low_pct + 2) rh_low_reported_ = false;
  }
  if (exh > 0 && exh < cfg::FAN_EXH_MIN_ON_PCT) exh = cfg::FAN_EXH_MIN_ON_PCT;
  out.fan_exh_pct = exh;

  // ---------- 循环风扇（F4）：一直低速吹前门；PTC 开时安全层会再提高 ----------
  out.fan_circ_pct = cfg::FAN_CIRC_BASE_PCT;

  // ---------- 水温（F5）：PI → 加热垫 ----------
  if (r.water_ok) out.heater_pct = water_pi_.update(recipe.water_c, r.water_c, dt);

  // ---------- 气泵（F19，Q6）：一直开 ----------
  out.air_pump_on = true;

  // ---------- 水路：补水（F14、F15）和排水（F16、F17）----------
  dir_changed_ = !first && r.dir_refill != last_dir_;
  last_dir_ = r.dir_refill;
  if (dir_changed_ && water_ != Water::IDLE) water_ = Water::IDLE;   // F17：开关一动，什么都停

  // 先判断要不要开始补水：开始的这一轮就开泵（2026-12-17 自测抓到：原来晚一轮）
  if (water_ == Water::IDLE) {
    bool time_up = minute >= recipe.topup_at_min && !topup_done_today_;
    if ((time_up || topup_requested_) && r.dir_refill && ml_today_ < cfg::TOPUP_MAX_ML_PER_DAY) {
      water_ = Water::TOPUP; water_since_ = now;
    }
    if (time_up) topup_done_today_ = true;   // 不管补没补成，今天的定时都算用掉了
    topup_requested_ = false;
  }

  uint32_t in_state = now - water_since_;
  switch (water_) {
    case Water::IDLE:
      break;
    case Water::TOPUP:
      out.pump_on = true;
      ml_today_ += cfg::PUMP_ML_PER_MIN * dt / 60.0f;
      if (r.water_full) { water_ = Water::IDLE; ev |= in_state < 500 ? EV_TOPUP_FULL_SKIP : EV_TOPUP_DONE; out.pump_on = false; }
      else if (ml_today_ >= cfg::TOPUP_MAX_ML_PER_DAY) { water_ = Water::IDLE; ev |= EV_TOPUP_DONE; out.pump_on = false; }
      // 超时由安全层判（S7，锁定报警）；这里多给半秒让安全层先看到，然后自己也停
      else if (in_state > cfg::TOPUP_TIMEOUT_MS + 500) { water_ = Water::IDLE; out.pump_on = false; }
      break;
    case Water::DRAIN_PRIME:
      out.pump_on = true;
      if (in_state >= cfg::DRAIN_PRIME_MS) { water_ = Water::DRAIN_RUN; water_since_ = now; }
      break;
    case Water::DRAIN_RUN:
      out.pump_on = true;
      if (r.water_low) { water_ = Water::DRAIN_EXTRA; water_since_ = now; }
      else if (in_state >= cfg::DRAIN_MAX_MS) { water_ = Water::IDLE; out.pump_on = false; ev |= EV_DRAIN_DONE; }
      break;
    case Water::DRAIN_EXTRA:
      out.pump_on = true;
      if (in_state >= cfg::DRAIN_EXTRA_MS) { water_ = Water::IDLE; out.pump_on = false; ev |= EV_DRAIN_DONE; }
      break;
  }
  if (isDraining()) { out.heater_pct = 0; out.air_pump_on = false; }   // F16：排水时关加热和气泵

  // ---------- 振动授粉（F21，Q7）----------
  if (recipe.flowering && on && minute >= recipe.vibrate_at_min && !vibrated_today_) {
    vibrated_today_ = true;
    vibrate_until_ = now + recipe.vibrate_s * 1000UL;
    ev |= EV_VIBRATED;
  }
  out.vibrate_on = (int32_t)(vibrate_until_ - now) > 0;

  return ev;
}
