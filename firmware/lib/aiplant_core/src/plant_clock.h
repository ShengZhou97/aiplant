// aiplant 的“植物时钟”（REQUIREMENTS.md F6、N3、Q12）
//
// 控制板没有时钟芯片，时间只能靠联网对时。Q12 人定分三种情况：
//   ① 软重启（没断电）：主程序把时间存在 RTC 内存里，开机交给 restore()，接着用。
//   ② 断过电、又没网：不知道几点。就假装“开机这一刻是早上开灯的时间”，
//      于是自动按 16 小时亮、8 小时暗走，保证有暗期。屏幕提示“时间未知”。
//   ③ 重新联网：sync() 拿到真实时间，但不一下子跳过去，
//      而是每小时最多挪 SLEW_MIN_PER_HOUR 分钟，慢慢对齐，
//      免得灯一天亮两次、或者把暗期切掉。
//
// 纯逻辑：不碰硬件，时间都由调用者传进来（毫秒），方便测试。

#pragma once
#include <stdint.h>

class PlantClock {
 public:
  enum Mode : uint8_t { UNKNOWN, ESTIMATED, SYNCED };

  static constexpr int32_t MIN_PER_DAY = 24 * 60;
  static constexpr int32_t SLEW_MIN_PER_HOUR = 10;  // 临时：每小时最多挪 10 分钟 → 暗期最多被压缩约 1/6

  // 情况 ②：开机时完全不知道时间
  void startUnknown(uint32_t now_ms, uint16_t light_on_min);

  // 情况 ①：软重启后，从 RTC 内存恢复（minute_of_day = 重启前那一刻是几点几分）
  void restore(uint32_t now_ms, uint16_t minute_of_day, Mode previous_mode);

  // 情况 ③：联网对时拿到真实的“几点几分”
  void sync(uint32_t now_ms, uint16_t real_minute_of_day);

  // 现在“植物时间”是一天中的第几分钟（0–1439）
  uint16_t minuteOfDay(uint32_t now_ms);

  Mode mode() const { return mode_; }

 private:
  void advance(uint32_t now_ms);
  uint32_t last_ms_ = 0;
  uint32_t ms_acc_ = 0;        // 不满一分钟的毫秒
  int32_t minute_ = 0;         // 当前植物时间（一天中的第几分钟）
  int32_t pending_ = 0;        // 还要慢慢挪的分钟数（正 = 往后拨，负 = 往前拨）
  uint32_t slew_acc_ms_ = 0;   // 挪时间用的计时
  Mode mode_ = UNKNOWN;
};

// 现在该不该开灯？开灯时段可以跨过半夜（比如 20:00 开、开 12 小时）。
bool isLightOn(uint16_t minute_of_day, uint16_t on_min, uint16_t duration_min);
