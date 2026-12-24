#include "plant_clock.h"

static int32_t wrapDay(int32_t m) {
  m %= PlantClock::MIN_PER_DAY;
  return m < 0 ? m + PlantClock::MIN_PER_DAY : m;
}

void PlantClock::startUnknown(uint32_t now_ms, uint16_t light_on_min) {
  last_ms_ = now_ms; ms_acc_ = 0; slew_acc_ms_ = 0;
  minute_ = wrapDay(light_on_min);   // 假装现在是开灯时刻 → 先亮 16 小时，再暗 8 小时
  pending_ = 0;
  mode_ = UNKNOWN;
}

void PlantClock::restore(uint32_t now_ms, uint16_t minute_of_day, Mode previous_mode) {
  last_ms_ = now_ms; ms_acc_ = 0; slew_acc_ms_ = 0;
  minute_ = wrapDay(minute_of_day);
  pending_ = 0;
  // 重启前是真时间，重启后只差几秒，算“估计的”；重启前就不知道，现在也还是不知道
  mode_ = previous_mode == UNKNOWN ? UNKNOWN : ESTIMATED;
}

void PlantClock::sync(uint32_t now_ms, uint16_t real_minute_of_day) {
  advance(now_ms);
  int32_t diff = wrapDay((int32_t)real_minute_of_day - minute_);  // 0–1439，往后拨要拨多少
  if (diff > MIN_PER_DAY / 2) diff -= MIN_PER_DAY;                // 取近的方向：往前拨更近就往前
  pending_ = diff;
  if (diff >= -1 && diff <= 1) { minute_ = wrapDay(real_minute_of_day); pending_ = 0; }  // 只差 1 分钟内：直接对上
  mode_ = SYNCED;
}

void PlantClock::advance(uint32_t now_ms) {
  uint32_t dt = now_ms - last_ms_;   // 无符号相减：millis() 绕回 0 时也对（课程第 2 课）
  last_ms_ = now_ms;
  ms_acc_ += dt;
  minute_ = wrapDay(minute_ + (int32_t)(ms_acc_ / 60000));
  ms_acc_ %= 60000;

  // 慢慢挪：每过 6 分钟挪 1 分钟 = 每小时 10 分钟
  if (pending_ != 0) {
    slew_acc_ms_ += dt;
    const uint32_t step_ms = 3600000UL / SLEW_MIN_PER_HOUR;
    while (slew_acc_ms_ >= step_ms && pending_ != 0) {
      slew_acc_ms_ -= step_ms;
      int32_t s = pending_ > 0 ? 1 : -1;
      minute_ = wrapDay(minute_ + s);
      pending_ -= s;
    }
  } else {
    slew_acc_ms_ = 0;
  }
}

uint16_t PlantClock::minuteOfDay(uint32_t now_ms) {
  advance(now_ms);
  return (uint16_t)minute_;
}

bool isLightOn(uint16_t minute_of_day, uint16_t on_min, uint16_t duration_min) {
  if (duration_min == 0) return false;
  int32_t since_on = wrapDay((int32_t)minute_of_day - on_min);  // 开灯以后过了多少分钟
  return since_on < duration_min;
}
