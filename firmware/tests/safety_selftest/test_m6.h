// M6（表情、关怀提醒）的测试
#pragma once
#include "mood.h"
#include <string.h>

static void check(const char* name, bool ok);

static void testMood() {
  MoodEngine e; MoodInputs in;
  in.air_ok = true; in.air_c = 22; in.air_target = 22; in.co2_ok = true; in.co2_ppm = 600;
  in.now_ms = 1000;
  check("表情：平常 = 开心", e.update(in) == Mood::HAPPY);
  in.light_on = false; in.now_ms = 1100;
  check("表情：关灯 = 睡觉（F24）", e.update(in) == Mood::SLEEP);
  in.light_on = true; in.touched = true; in.now_ms = 1200;
  check("表情：被摸 = 好痒（F20）", e.update(in) == Mood::ITCHY);
  in.touched = false; in.now_ms = 1200 + MoodEngine::ITCHY_MS + 100;
  check("表情：3 秒后回到开心", e.update(in) == Mood::HAPPY);
  in.co2_ppm = 1000; in.now_ms += 5000;
  check("表情：CO₂ 一下涨 400 = 有人吹气 → 谢谢（F13）", e.update(in) == Mood::THANKS && e.blowDetected());
  in.now_ms += 1000;
  e.update(in);
  check("表情：一口气只算一次", !e.blowDetected());
  MoodEngine e2; MoodInputs c = in; c.co2_ppm = 600; c.air_c = 17; c.now_ms = 100;
  check("表情：比目标低 5°C = 冷", e2.update(c) == Mood::COLD);
  c.faults = F_WATER_LOW; c.water_low = true;
  check("表情：缺水 = 渴了（故障优先）", e2.update(c) == Mood::THIRSTY);
  c.faults = W_CO2_HIGH; c.water_low = false; c.air_c = 22;
  check("表情：只是提示（CO₂ 高）不算故障", e2.update(c) == Mood::HAPPY);
}

static void testCare() {
  CareInputs ci;
  check("关怀：没什么事就不说话", careMessage(ci)[0] == 0);
  ci.room_ok = true; ci.room_c = 12; ci.room_rh = 50;
  check("关怀：你那边 < 15°C 提醒（F25）", strstr(careMessage(ci), "冷") != nullptr);
  ci.room_c = 20; ci.room_rh = 30;
  check("关怀：空气 < 35% 提醒（F25）", strstr(careMessage(ci), "干") != nullptr);
  ci.room_rh = 50; ci.days_untouched = 3;
  check("关怀：3 天没摸 → 好久没见你了（设计稿的话）", strstr(careMessage(ci), "好久没见") != nullptr);
}
