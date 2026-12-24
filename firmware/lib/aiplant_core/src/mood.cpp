#include "mood.h"
#include <stdio.h>

Mood MoodEngine::update(const MoodInputs& in) {
  uint32_t now = in.now_ms;
  // 被摸：刚摸上的那一刻开始算 3 秒
  if (in.touched && !was_touched_) itchy_until_ = now + ITCHY_MS;
  was_touched_ = in.touched;

  // 吹气：30 秒窗口里 CO₂ 比窗口内最低点高出 300 ppm
  blow_ = false;
  if (in.co2_ok) {
    if (!co2_started_ || in.co2_ppm < co2_min_ || now - co2_min_t_ > BLOW_WINDOW_MS) {
      co2_min_ = in.co2_ppm; co2_min_t_ = now; co2_started_ = true;
    }
    if (in.co2_ppm - co2_min_ >= BLOW_RISE_PPM) {
      blow_ = true; thanks_until_ = now + THANKS_MS;
      co2_min_ = in.co2_ppm; co2_min_t_ = now;   // 一口气只算一次
    }
  }

  if (in.faults & 0xFFFFu) return in.water_low ? Mood::THIRSTY : Mood::WORRIED;   // 有故障：缺水单独一个表情
  if ((int32_t)(itchy_until_ - now) > 0) return Mood::ITCHY;
  if ((int32_t)(thanks_until_ - now) > 0) return Mood::THANKS;
  if (in.milestone) return Mood::CELEBRATE;
  if (!in.light_on) return Mood::SLEEP;
  if (in.air_ok && in.air_c < in.air_target - COLD_BELOW_C) return Mood::COLD;
  if (in.air_ok && in.air_c > in.air_target + HOT_ABOVE_C) return Mood::HOT;
  return Mood::HAPPY;
}

const char* moodText(Mood m) {
  switch (m) {
    case Mood::HAPPY: return "今天也很好";
    case Mood::ITCHY: return "好痒";
    case Mood::THANKS: return "谢谢你的气";
    case Mood::THIRSTY: return "我渴了";
    case Mood::COLD: return "有点冷";
    case Mood::HOT: return "有点热";
    case Mood::CELEBRATE: return "开花啦";
    case Mood::SLEEP: return "我睡啦";
    case Mood::WORRIED: return "出问题了";
  }
  return "";
}

// PM2.5 阈值出处：GB 3095-2012 环境空气质量标准，24 小时平均浓度限值：一级 35、二级 75 µg/m³。
// 其他阈值：临时（AI 定），人看了再调。
const char* careMessage(const CareInputs& in) {
  if (in.room_ok && in.room_c < 15) return "你那边冷，加件衣服";     // F25：你那边 < 15°C（设计稿）
  if (in.pm_ok && in.pm25 > 75) return "外面空气差，少开窗";            // 超过二级限值
  if (in.room_ok && in.room_rh < 35) return "屋里太干了，多喝水";        // F25：空气 < 35%（设计稿）
  if (in.days_untouched >= 3) return "好久没见你了";                     // 设计稿的话；3 天：临时
  // 空气好：只在上午 10 点那一个小时说（临时），不然整天都挂着这句
  if (in.pm_ok && in.pm25 <= 35 && in.minute >= 600 && in.minute < 660) {
    if (in.out_t_ok && in.out_c < 10) return "空气好，开窗十分钟";      // 设计稿：冬天“开 10 分钟就关”；10°C：临时
    return "外面空气好，开开窗";
  }
  return "";
}

const char* chooseHeadline(const HeadlineInputs& in) {
  if (in.drain_prompt) return "按翻页键确认排水";
  if (in.draining) return "正在排水";
  if (in.co2_high) return "吹够啦，歇一下";                 // F12：CO₂ 超过 1500 ppm
  if (in.greeting && in.greeting[0]) return in.greeting;
  if (in.note && in.note[0]) return in.note;
  if (in.care && in.care[0]) return in.care;
  return moodText(in.mood);
}

bool formatDate(char* out, unsigned cap, int month, int day, int wday) {
  static const char* W[7] = {"日", "一", "二", "三", "四", "五", "六"};
  if (month < 1 || month > 12 || day < 1 || day > 31 || wday < 0 || wday > 6) return false;
  return snprintf(out, cap, "%d月%d日 周%s", month, day, W[wday]) < (int)cap;
}
