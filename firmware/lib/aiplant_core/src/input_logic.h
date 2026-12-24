// 按键防抖、触摸判断、“风扇转没转”（M3）。纯逻辑，时间由调用者传入，方便测试。

#pragma once
#include <stdint.h>

// ---------- 按键防抖（课程第 31 课）----------
// 机械按键按下时触点会“弹”几毫秒，读到 0101… 乱跳。
// 办法：读数要连续稳定 STABLE_MS 才算数。
class Debouncer {
 public:
  static constexpr uint32_t STABLE_MS = 30;  // 临时：常见按键弹跳 < 20ms，到货用串口打印看
  // raw_pressed：这一刻读到的“按下没有”。返回防抖后的状态
  bool update(bool raw_pressed, uint32_t now_ms) {
    if (raw_pressed != last_raw_) { last_raw_ = raw_pressed; since_ = now_ms; }
    if (raw_pressed != stable_ && (uint32_t)(now_ms - since_) >= STABLE_MS) {
      stable_ = raw_pressed;
      if (stable_) pressed_event_ = true; else released_event_ = true;
    }
    return stable_;
  }
  bool pressed() const { return stable_; }
  // 读一次就清掉的“刚按下 / 刚松开”事件
  bool takePressed() { bool e = pressed_event_; pressed_event_ = false; return e; }
  bool takeReleased() { bool e = released_event_; released_event_ = false; return e; }

 private:
  bool last_raw_ = false, stable_ = false;
  bool pressed_event_ = false, released_event_ = false;
  uint32_t since_ = 0;
};

// ---------- 触摸（F20）----------
// ESP32-S3 的 touchRead()：手指（或接在电极上的植物 + 人）一碰，数值变大。
// 营养液、温度会让“不碰时的值”慢慢漂，所以用“基线”跟着慢慢走，只看突然变大多少。
class TouchDetector {
 public:
  // 临时：变大超过基线的 RATIO 就算摸。到货做 F20 的“摸 20 次、不摸 20 次”实验来定
  static constexpr float RATIO = 0.05f;
  static constexpr float BASELINE_ALPHA = 0.01f;  // 基线每次只跟 1%，慢慢跟
  bool update(uint32_t raw) {
    if (baseline_ <= 0) baseline_ = (float)raw;          // 第一次：当作不碰
    float diff = ((float)raw - baseline_) / baseline_;
    bool now_touched = touched_ ? diff > RATIO / 2 : diff > RATIO;   // 回差：松开要掉回一半
    if (!now_touched) baseline_ += BASELINE_ALPHA * ((float)raw - baseline_);  // 只在不碰时更新基线
    if (now_touched && !touched_) events_++;
    touched_ = now_touched;
    return touched_;
  }
  bool touched() const { return touched_; }
  uint32_t events() const { return events_; }   // 一共被摸了几次（每天由主程序清零）
  void clearEvents() { events_ = 0; }
  float baseline() const { return baseline_; }

 private:
  float baseline_ = 0;
  bool touched_ = false;
  uint32_t events_ = 0;
};

// ---------- “在动吗”：一个电平隔一会儿就变一次，就算在动 ----------
// 用在排气风扇转速线（PCF8574 P2）：PCF8574 读得慢，数不清脉冲，只能看“变没变”
class ActivityDetector {
 public:
  explicit ActivityDetector(uint32_t window_ms) : window_ms_(window_ms) {}
  bool update(bool level, uint32_t now_ms) {
    if (!started_) { started_ = true; last_level_ = level; last_change_ = now_ms - window_ms_; }
    if (level != last_level_) { last_level_ = level; last_change_ = now_ms; }
    return (uint32_t)(now_ms - last_change_) < window_ms_;
  }
 private:
  uint32_t window_ms_;
  bool started_ = false, last_level_ = false;
  uint32_t last_change_ = 0;
};
