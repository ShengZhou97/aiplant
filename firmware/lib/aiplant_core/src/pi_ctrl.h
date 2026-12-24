// PI 控制器（M4，课程第 7–9 课和 learn/pid_lab.html）
//
// 输出 = Kp × 误差 + 积分项；积分项 = 把误差按时间累加 × Kp / Ti
// 只用 P 和 I，不用 D：温度变化慢、传感器有噪声，D 只会把噪声放大（课程第 8 课）。
// 防积分饱和（anti-windup）：输出已经顶到 0 或 100 时，不再往同一个方向累加（课程第 9 课）。

#pragma once
#include <stdint.h>

class PiCtrl {
 public:
  PiCtrl(float kp, float ti_s) : kp_(kp), ti_s_(ti_s) {}

  // target、measured：°C；dt_s：距上一次多少秒。返回 0–100（%）
  float update(float target, float measured, float dt_s) {
    float err = target - measured;
    float p = kp_ * err;
    float out = p + integ_;
    bool saturated_hi = out >= 100 && err > 0;
    bool saturated_lo = out <= 0 && err < 0;
    if (!saturated_hi && !saturated_lo && ti_s_ > 0) integ_ += kp_ * err * dt_s / ti_s_;
    if (integ_ > 100) integ_ = 100;
    if (integ_ < 0) integ_ = 0;   // 加热只能加、不能“制冷”，积分项不为负
    out = p + integ_;
    return out < 0 ? 0 : (out > 100 ? 100 : out);
  }
  void reset() { integ_ = 0; }
  float integral() const { return integ_; }

 private:
  float kp_, ti_s_;
  float integ_ = 0;
};
