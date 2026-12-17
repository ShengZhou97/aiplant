#include "mood.h"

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

// 阈值：临时，人看了再调。PM2.5 的 75 出处：GB 3095-2012 二级 24 小时平均浓度限值 75 µg/m³
const char* careMessage(const CareInputs& in) {
  if (in.room_ok && in.room_c < 15) return "你那边好冷，加件衣服";     // F25：你那边 < 15°C
  if (in.outdoor_ok && in.pm25 > 75) return "外面空气不好，少开窗";
  if (in.room_ok && in.room_rh < 35) return "屋里太干了，多喝水";        // F25：空气 < 35%
  if (in.days_untouched >= 3) return "好几天没摸我了";                   // 临时：3 天
  return "";
}
