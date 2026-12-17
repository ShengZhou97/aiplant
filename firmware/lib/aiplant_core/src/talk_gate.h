// 小鸟的“录音闸门”（REQUIREMENTS.md F41、S20、S21、S22）
//
// 只有三种情况下才“听”：控制板说了 start、离 start 不到 30 秒、和控制板还连着。
// 任何一条不满足，就关。默认是关的（隐私落在安全的一边，课程第 4、28 课）。
// 麦克风的硬件电源开关（S20）在这段代码之外，软件管不着它——这正是它的意义。
//
// 纯逻辑，时间由调用者传进来，方便测试。

#pragma once
#include <stdint.h>

class TalkGate {
 public:
  void start(uint32_t now_ms) { listening_ = true; started_ms_ = now_ms; }
  void stop() { listening_ = false; }

  // 每轮调用：link_ok = 最近还收得到控制板的心跳
  // 返回 true = 这一刻可以录音
  bool update(uint32_t now_ms, bool link_ok, uint32_t max_ms) {
    if (listening_ && (uint32_t)(now_ms - started_ms_) >= max_ms) listening_ = false;  // S21 最长 30 秒
    if (!link_ok) listening_ = false;                                                  // S22 掉线就不听
    return listening_;
  }

  bool listening() const { return listening_; }

 private:
  bool listening_ = false;
  uint32_t started_ms_ = 0;
};
