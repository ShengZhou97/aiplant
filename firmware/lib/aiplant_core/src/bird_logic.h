// 小鸟相关的纯逻辑（M7），可以测试。
//
// PhotoSchedule：开灯时每个整点拍一张（Q9 人定：每小时一张、开灯时）。由控制板决定什么时候拍，
//   因为只有控制板知道灯开没开；到点发 {"cmd":"photo"} 给小鸟。
// LinkWatch：小鸟判断“和控制板还连着吗”（S22）。控制板每 10 秒发一次遥测，小鸟也订阅它；
//   超过 LINK_TIMEOUT_MS 收不到，或者收到控制板 offline（遗嘱），就算断了 → 录音闸门马上关。

#pragma once
#include <stdint.h>

class PhotoSchedule {
 public:
  // 每轮调用。返回 true = 现在该拍了（每个整点最多一次）
  bool due(uint16_t minute, bool light_on) {
    int hour = minute / 60;
    if (!light_on) return false;
    if (minute % 60 != 0 || hour == last_hour_) return false;
    last_hour_ = hour;
    return true;
  }
 private:
  int last_hour_ = -1;
};

class LinkWatch {
 public:
  void heard(uint32_t now_ms) { last_ = now_ms; heard_ = true; }        // 收到控制板的任何消息
  void boxState(bool online, uint32_t now_ms) { online_ = online; if (online) heard(now_ms); }
  bool ok(uint32_t now_ms, bool mqtt_ok, uint32_t timeout_ms) const {
    return mqtt_ok && online_ && heard_ && (uint32_t)(now_ms - last_) < timeout_ms;
  }
 private:
  uint32_t last_ = 0;
  bool heard_ = false, online_ = false;
};
