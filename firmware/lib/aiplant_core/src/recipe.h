// 配方（M4、M5）：植物要什么环境。默认值来自 aiplant_config.h；电脑可以下发新配方（C5）。
// 电脑发来的数先过 validate()：不合理的一律拒收，用旧的（课程第 13、27 课：“边界检查”）。

#pragma once
#include <stdint.h>
#include "aiplant_config.h"

struct Recipe {
  uint32_t version = 0;                          // 电脑每发一次 +1；0 = 出厂默认
  float air_day_c = cfg::AIR_DAY_C;
  float air_night_c = cfg::AIR_NIGHT_C;
  float water_c = cfg::WATER_C;
  uint16_t light_on_min = cfg::LIGHT_ON_MIN;
  uint16_t light_duration_min = cfg::LIGHT_DURATION_MIN;
  float lamp_pct = 100;                          // 待查：按 DLI 15–20 和实测光强反推（F7）
  float rh_max_pct = 80;                         // Q3：上限 = min(防雾上限, 80%)
  float rh_alarm_low_pct = 55;                   // Q3：低于 55% 只报警
  bool  flowering = false;                       // Q7：人在仪表盘标“已开花”后才振动授粉
  uint16_t vibrate_at_min = 12 * 60;             // Q7：每天 12:00
  uint16_t vibrate_s = 3;                        // 待查：Q7“秒数到货试”，3 秒是临时值
  uint16_t topup_at_min = cfg::TOPUP_AT_MIN;     // Q5：每天 12:00 补水
};

// 合理范围（临时，AI 提议，人审）：目的是挡住打错字、单位弄错（比如华氏度）这种明显错误，
// 不是替代安全层。安全层的超温上限（Q13）在这之外照样管。
namespace recipe_limits {
constexpr float AIR_MIN_C = 10, AIR_MAX_C = 30;      // 番茄生长温度的大致范围；上限比超温 35°C 低 5°C
constexpr float WATER_MIN_C = 15, WATER_MAX_C = 25;  // 上限比水温超温 30°C 低 5°C
constexpr float RH_MAX_MIN = 50, RH_MAX_MAX = 80;    // 上限不能超过 Q3 的 80%
}

// 返回空字符串 = 合格；否则返回拒收原因（中文，给屏幕和日志）
inline const char* validateRecipe(const Recipe& r) {
  using namespace recipe_limits;
  if (r.air_day_c < AIR_MIN_C || r.air_day_c > AIR_MAX_C) return "白天温度超出 10–30°C";
  if (r.air_night_c < AIR_MIN_C || r.air_night_c > AIR_MAX_C) return "夜间温度超出 10–30°C";
  if (r.water_c < WATER_MIN_C || r.water_c > WATER_MAX_C) return "水温超出 15–25°C";
  if (r.light_on_min >= 1440) return "开灯时间不对";
  if (r.light_duration_min > cfg::LIGHT_MAX_MIN) return "开灯太久，必须留暗期（F6）";
  if (r.lamp_pct < 0 || r.lamp_pct > 100) return "亮度超出 0–100%";
  if (r.rh_max_pct < RH_MAX_MIN || r.rh_max_pct > RH_MAX_MAX) return "湿度上限超出 50–80%";
  if (r.rh_alarm_low_pct < 0 || r.rh_alarm_low_pct >= r.rh_max_pct) return "湿度下限不对";
  if (r.vibrate_at_min >= 1440 || r.topup_at_min >= 1440) return "定时不对";
  if (r.vibrate_s > 60) return "振动太久（>60 秒）";
  return "";
}
