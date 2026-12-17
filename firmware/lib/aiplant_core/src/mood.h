// 屏幕上的表情和关怀提醒（M6，F8、F13、F20、F24、F25）。纯逻辑，可以测试。
//
// 表情只有一个，按“优先级”选：故障最先，其次是刚发生的互动，最后是平常状态。
// 关怀提醒：说话像朋友，口语、简短、不说教（F25）。

#pragma once
#include <stdint.h>

enum class Mood : uint8_t { HAPPY, ITCHY, THANKS, THIRSTY, COLD, HOT, CELEBRATE, SLEEP, WORRIED };

struct MoodInputs {
  uint32_t now_ms = 0;
  uint32_t faults = 0;            // 安全层的故障位（低 16 位是故障）
  bool light_on = true;
  bool touched = false;           // 这一刻正被摸
  bool co2_ok = false; float co2_ppm = 0;
  bool water_low = false;
  bool air_ok = false; float air_c = 0, air_target = 22;
  bool milestone = false;         // 电脑说“开花了 / 结果了”（M5 之后由事件触发）
};

class MoodEngine {
 public:
  // 临时值，全部待人看效果再调
  static constexpr uint32_t ITCHY_MS = 3000;       // 被摸后“好痒”显示 3 秒
  static constexpr uint32_t THANKS_MS = 10000;     // 吹气后“谢谢”显示 10 秒
  static constexpr float BLOW_RISE_PPM = 300;      // 30 秒内 CO₂ 涨 300 ppm 以上 = 有人对着吹气
  static constexpr uint32_t BLOW_WINDOW_MS = 30000;
  static constexpr float COLD_BELOW_C = 3, HOT_ABOVE_C = 4;   // 比目标低 3°C 难受、高 4°C 难受

  Mood update(const MoodInputs& in);
  bool blowDetected() const { return blow_; }   // 这一轮刚检测到吹气

 private:
  uint32_t itchy_until_ = 0, thanks_until_ = 0;
  float co2_min_ = 0; uint32_t co2_min_t_ = 0; bool co2_started_ = false;
  bool blow_ = false, was_touched_ = false;
};

const char* moodText(Mood m);   // 表情旁边那句话

// ---------- 关怀提醒（F25）----------
struct CareInputs {
  bool room_ok = false; float room_c = 0, room_rh = 0;   // 你那边（箱外传感器）
  bool pm_ok = false; float pm25 = 0;                   // 电脑发来的室外 PM2.5
  bool out_t_ok = false; float out_c = 0;               // 电脑发来的室外温度
  int minute = -1;                                      // 当地时间（一天第几分钟）；-1 = 不知道
  uint32_t days_untouched = 0;
};
// 返回一句提醒（UTF-8），没有就返回空字符串。多条同时满足时只说最要紧的一条
const char* careMessage(const CareInputs& in);

// 主页那一句话说什么（F8、F12、F25）。按要紧程度排：排水提示 > 正在排水 > 吹气太多 > 开关灯问候 > 电脑说的话 > 关怀 > 表情的话
struct HeadlineInputs {
  bool drain_prompt = false, draining = false, co2_high = false;
  const char* greeting = "";   // 开关灯 1 分钟内
  const char* note = "";       // 电脑发来的、还没过期的
  const char* care = "";
  Mood mood = Mood::HAPPY;
};
const char* chooseHeadline(const HeadlineInputs& in);

// “12月17日 周四”。month 1–12，day 1–31，wday 0 = 周日。不合理就返回 false
bool formatDate(char* out, unsigned cap, int month, int day, int wday);
