// 两个按键怎么用（2026-12-23 人定：静音键没装，静音和复位改到翻页、说话两个键上）
//
//   左键（翻页）短按      → 翻页 / 确认排水；正在长响时，先当“静音”用
//   右键（说话）按住      → 对小鸟说话
//   两个键一起按住 3 秒   → 复位锁定的故障（S15：人要在箱子旁边）
//
// 翻页在“松开”时才算：不然想按两个键复位时，先碰到左键就会翻页，甚至开始排水。
// 纯逻辑，不碰引脚。
#pragma once
#include <stdint.h>
#include "safety.h"

class ButtonLogic {
 public:
  static constexpr uint32_t RESET_MS = 3000;   // 临时：防误碰
  struct Out { bool page = false, mute = false, reset = false, talk = false; };

  Out update(bool page, bool talk, bool danger, uint32_t now) {
    Out o;
    if (page && talk && !both_) { both_ = true; bothAt_ = now; resetDone_ = false; }
    if (page && !lastPage_) { used_ = danger; o.mute = danger; }
    if (!page && lastPage_ && !used_ && !both_) o.page = true;
    if (both_) {
      if (!(page && talk)) bothAt_ = now;      // 中途松了一个：重新数 3 秒
      else if (!resetDone_ && (uint32_t)(now - bothAt_) >= RESET_MS) { o.reset = true; resetDone_ = true; }
      if (!page && !talk) both_ = false;       // 两个都松开才算结束
    }
    o.talk = talk && !both_;                   // 按两个键时不录音
    lastPage_ = page;
    return o;
  }

 private:
  bool lastPage_ = false, used_ = false, both_ = false, resetDone_ = false;
  uint32_t bothAt_ = 0;
};

// 静音：只管声音。静音以后又来了“新的”故障 → 自动取消，重新响（缺水除外，它不急）
class MuteState {
 public:
  void press(uint32_t faults) { on_ = true; known_ = faults; }
  bool update(uint32_t faults) {
    faults &= ALARMING;
    if (!faults || (faults & ~known_ & ~F_WATER_LOW)) on_ = false;
    known_ &= faults;      // 好了又坏的，也算新的
    return on_;
  }
  bool on() const { return on_; }
  void off() { on_ = false; }
 private:
  bool on_ = false;
  uint32_t known_ = 0;
};
