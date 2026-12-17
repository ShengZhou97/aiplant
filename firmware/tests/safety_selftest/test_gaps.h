// 补齐需求时加的测试：日期、主页那句话怎么选、关怀补全、日程和电脑的话、中文字符串不切半个字
#pragma once
#include "mood.h"
#include "messages.h"
#include "json_mini.h"
#include <string.h>

static void check(const char* name, bool ok);

static void testHeadline() {
  HeadlineInputs h;
  check("主页：平常说表情的话", !strcmp(chooseHeadline(h), moodText(Mood::HAPPY)));
  h.care = "屋里太干了，多喝水";
  check("主页：有关怀就说关怀", !strcmp(chooseHeadline(h), h.care));
  h.note = "今天有 2 朵花等你";
  check("主页：电脑的话比关怀要紧", !strcmp(chooseHeadline(h), h.note));
  h.greeting = "早上好";
  check("主页：开灯问候比电脑的话要紧", !strcmp(chooseHeadline(h), "早上好"));
  h.co2_high = true;
  check("主页：CO₂ 太高 → 吹够啦（F12）", strstr(chooseHeadline(h), "吹够啦") != nullptr);
  h.drain_prompt = true;
  check("主页：排水提示最要紧", strstr(chooseHeadline(h), "排水") != nullptr);
}

static void testDate() {
  char b[32];
  check("日期：12月17日 周四", formatDate(b, sizeof b, 12, 17, 4) && !strcmp(b, "12月17日 周四"));
  check("日期：周日是 0", formatDate(b, sizeof b, 1, 1, 0) && strstr(b, "周日") != nullptr);
  check("日期：13 月不合理 → 不显示", !formatDate(b, sizeof b, 13, 1, 0));
  char small[6];
  check("日期：放不下 → 不显示半截", !formatDate(small, sizeof small, 12, 17, 4));
}

static void testCareMore() {
  CareInputs c; c.pm_ok = true; c.pm25 = 20; c.minute = 630;
  check("关怀：上午 10 点空气好 → 开开窗", !strcmp(careMessage(c), "外面空气好，开开窗"));
  c.out_t_ok = true; c.out_c = 3;
  check("关怀：外面冷 → 开窗十分钟（设计稿）", strstr(careMessage(c), "十分钟") != nullptr);
  c.minute = 900;
  check("关怀：别的时间不一直说空气好", careMessage(c)[0] == 0);
  c.minute = -1;
  check("关怀：时间不知道 → 不说", careMessage(c)[0] == 0);
  c.pm25 = 100;
  check("关怀：PM2.5 超过 75 → 少开窗（GB 3095 二级）", strstr(careMessage(c), "少开窗") != nullptr);
}

static void testScheduleNote() {
  const char* s = "{\"v\":1,\"s1\":\"14:00 授粉\",\"s2\":\"换营养液\"}";
  msg::Schedule sc;
  check("日程：收两条", msg::parseSchedule(s, strlen(s), sc) && sc.n == 2 && !strcmp(sc.item[0], "14:00 授粉"));
  const char* e = "{\"v\":1}";
  check("日程：空的也收（今天没有）", msg::parseSchedule(e, strlen(e), sc) && sc.n == 0);
  const char* bad = "{\"v\":2,\"s1\":\"x\"}";
  sc.n = 1;
  check("日程：版本不对不收", !msg::parseSchedule(bad, strlen(bad), sc) && sc.n == 1);
  msg::Note n;
  const char* t = "{\"v\":1,\"text\":\"第一朵花！\",\"ttl_s\":600,\"celebrate\":true}";
  check("电脑的话：文字、时长、庆祝", msg::parseNote(t, strlen(t), n) && !strcmp(n.text, "第一朵花！") && n.ttl_s == 600 && n.celebrate);
  const char* t2 = "{\"v\":1,\"text\":\"通通风\"}";
  check("电脑的话：默认显示 1 小时", msg::parseNote(t2, strlen(t2), n) && n.ttl_s == 3600 && !n.celebrate);
  const char* t3 = "{\"v\":1,\"text\":\"x\",\"ttl_s\":-5}";
  check("电脑的话：时长不合理不收", !msg::parseNote(t3, strlen(t3), n));
  // 长中文切到放得下为止，不留半个字
  const char* longs = "{\"text\":\"一二三四五\"}";
  char out[8];   // 只放得下 2 个汉字（6 字节）+ 结尾
  check("文字：太长 → 切在两个字之间", json::getString(longs, strlen(longs), "text", out, sizeof out) && !strcmp(out, "一二"));
}
