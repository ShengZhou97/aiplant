// 蜂鸣器怎么响（2026-12-23 人要求：别一上电就长响，好听一点）
//
// 安全层只说“要不要报警”（Outputs::buzzer_on）。这里决定响法：
//   危险（漏水、超温、传感器坏、补水超时、刚加热过时风扇停）→ 一直响，任何曲子都让路；
//   不急（缺水、没在加热时风扇停）                        → 滴滴两声，之后每分钟提醒一次；
//   没事                                                → 不响。开机放一段小节奏。
//
// 蜂鸣器是“有源”的：通电就响，只有一个音，所以曲子靠节奏认。
// 也能变调：飞快地开关电源（100–800 Hz 试过，太高、通电太短就没声）。开机曲《欢乐颂》用的就是这个。
// 只用没有版权的曲子。
//
// 纯逻辑，不碰引脚：step() 返回 OFF、STEADY 或频率（Hz）。
#pragma once
#include <stdint.h>
#include "safety.h"

struct Note { uint16_t hz, on_ms, off_ms; };   // hz = 0：一直通电（它自己的音）

namespace tunes {
// 罗西尼《威廉·退尔》序曲，赛马那段的节奏
constexpr Note WILLIAM_TELL[] = {
  {0,45,45},{0,45,45},{0,90,90}, {0,45,45},{0,45,45},{0,90,90},
  {0,45,45},{0,45,45},{0,90,90}, {0,90,90},{0,90,90},
  {0,45,45},{0,45,45},{0,90,90}, {0,45,45},{0,45,45},{0,90,90},
  {0,45,45},{0,45,45},{0,400,0}};
// 贝多芬《欢乐颂》第一句
constexpr Note ODE_TO_JOY[] = {
  {330,260,40},{330,260,40},{349,260,40},{392,260,40}, {392,260,40},{349,260,40},{330,260,40},{294,260,40},
  {262,260,40},{262,260,40},{294,260,40},{330,260,40}, {330,400,50},{294,110,40},{294,540,0}};
// 《更近我主》第一句（Lowell Mason，1856，没有版权）：相传是泰坦尼克号乐队最后演奏的曲子
constexpr Note NEARER[] = {
  {440,750,40},{392,490,40},{349,220,40}, {349,490,40},{294,220,40},{294,750,40},
  {262,750,40},{349,490,40},{440,220,40}, {392,1500,0}};
// 找它能变调的范围（调试用）：先长响一声作对比，再 100、200、400、800 Hz
constexpr Note SWEEP[] = {{0,500,500},{100,800,400},{200,800,400},{400,800,400},{800,800,0}};
constexpr Note CHIRP[] = {{0,60,90},{0,60,0}};   // 滴滴
}

class Beeper {
 public:
  static constexpr int OFF = -1, STEADY = 0;
  static constexpr uint32_t REMIND_MS = 60000;        // 临时：每分钟提醒一次
  static constexpr uint32_t HOT_MS = 5UL * 60000UL;   // 临时：停止加热 5 分钟内还算“热”，待实测
  static constexpr uint32_t SETTLE_MS = 3000;         // 临时：开机头 3 秒“读不到”先不出声（传感器还没读第一次）
  static constexpr uint32_t NOT_READ_YET = F_AIR_SENSOR | F_WATER_SENSOR | F_EXPANDER;
  static constexpr uint32_t GENTLE = F_WATER_LOW | F_FAN_STOP;

  template <int N> void play(const Note (&t)[N], uint32_t now) { notes_ = t; n_ = N; i_ = 0; since_ = now; }
  bool playing() const { return notes_ != nullptr; }
  bool danger() const { return danger_; }

  // alarm：安全层说要响（已经算过静音）；heating：PTC 现在有没有通电
  int step(uint32_t now, bool alarm, uint32_t faults, bool heating) {
    if (!started_) { started_ = true; bootAt_ = now; }
    if (settling_ && (uint32_t)(now - bootAt_) >= SETTLE_MS) settling_ = false;
    if (settling_ && (faults & NOT_READ_YET)) {      // 只是不出声；安全层该关的照样关
      faults &= ~NOT_READ_YET;
      if (!(faults & ALARMING)) alarm = false;
    }
    if (heating) { heated_ = true; heatAt_ = now; }
    else if (heated_ && (uint32_t)(now - heatAt_) >= HOT_MS) heated_ = false;
    // 风扇停的那一刻箱子还热 → 算危险，直到这个故障清掉
    if (!(faults & F_FAN_STOP)) fanDanger_ = false;
    else if (heated_) fanDanger_ = true;

    uint32_t gentle = faults & GENTLE;
    danger_ = alarm && ((faults & ALARMING & ~GENTLE) || fanDanger_ || !gentle);   // 说不清的，按危险算
    if (danger_) { notes_ = nullptr; seen_ = 0; return STEADY; }

    if (!alarm) seen_ = 0;
    else if (!playing()) {
      if ((gentle & ~seen_) || (uint32_t)(now - remindAt_) >= REMIND_MS) { play(tunes::CHIRP, now); remindAt_ = now; }
      seen_ = gentle;
    }
    return tune(now);
  }

 private:
  int tune(uint32_t now) {
    while (notes_) {
      const Note& k = notes_[i_];
      uint32_t t = now - since_;
      if (t < k.on_ms) return k.hz ? k.hz : STEADY;
      if (t < (uint32_t)k.on_ms + k.off_ms) return OFF;
      since_ += (uint32_t)k.on_ms + k.off_ms;
      if (++i_ >= n_) notes_ = nullptr;
    }
    return OFF;
  }
  const Note* notes_ = nullptr; int n_ = 0, i_ = 0;
  uint32_t since_ = 0, remindAt_ = 0, heatAt_ = 0, seen_ = 0;
  uint32_t bootAt_ = 0; bool started_ = false, settling_ = true;
  bool heated_ = false, fanDanger_ = false, danger_ = false;
};
