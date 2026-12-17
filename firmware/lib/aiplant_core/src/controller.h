// 控制器（M4）：根据读数和配方，算出“想要”的输出。纯逻辑，可以测试。
//
// 它只管“想要”，安全层（safety.cpp）在它后面说了算。所以这里可以写得“乐观”一点，
// 比如不用操心风扇停转时 PTC 要关——那是安全层的事（课程第 11 课：分层）。

#pragma once
#include <stdint.h>
#include "readings.h"
#include "recipe.h"
#include "safety.h"
#include "pi_ctrl.h"

class Controller {
 public:
  enum class Water : uint8_t { IDLE, TOPUP, DRAIN_PRIME, DRAIN_RUN, DRAIN_EXTRA };
  enum Event : uint32_t {   // 这一轮发生的事（给屏幕表情和 MQTT 事件用）
    EV_NONE = 0, EV_LIGHT_ON = 1, EV_LIGHT_OFF = 2, EV_TOPUP_DONE = 4, EV_TOPUP_FULL_SKIP = 8,
    EV_DRAIN_DONE = 16, EV_VIBRATED = 32, EV_RH_LOW = 64,
  };

  Recipe recipe;

  // 每 100ms 调一次。minute = 植物时间（0–1439）。返回这一轮的事件位
  uint32_t step(const Readings& r, uint16_t minute, uint32_t now_ms, Outputs& out);

  // 排水：人在屏幕上（或仪表盘）确认后调用。只在方向开关拨到“排水”时有效（F16）
  bool startDrain(const Readings& r);
  void cancelDrain() { if (isDraining()) water_ = Water::IDLE; }
  // 手动补水一次（测试用 / 仪表盘按钮）
  void requestTopup() { topup_requested_ = true; }

  // 给安全层的信息
  void fillSafety(SafetyInputs& in) const;

  Water water() const { return water_; }
  bool isDraining() const { return water_ == Water::DRAIN_PRIME || water_ == Water::DRAIN_RUN || water_ == Water::DRAIN_EXTRA; }
  float topupMlToday() const { return ml_today_; }
  float rhLimit() const { return rh_limit_; }
  float airTarget() const { return air_target_; }
  bool lightOn() const { return light_on_; }

 private:
  PiCtrl air_pi_{cfg::AIR_KP, cfg::AIR_TI_S};
  PiCtrl water_pi_{cfg::WATER_KP, cfg::WATER_TI_S};
  uint32_t last_ms_ = 0;
  bool started_ = false;
  int last_minute_ = -1;
  bool light_on_ = false;
  float air_target_ = 0, rh_limit_ = 80;

  Water water_ = Water::IDLE;
  uint32_t water_since_ = 0;
  float ml_today_ = 0;
  bool topup_done_today_ = false, topup_requested_ = false, dir_changed_ = false, last_dir_ = false;

  bool vibrated_today_ = false;
  uint32_t vibrate_until_ = 0;
  bool rh_low_reported_ = false;
};
