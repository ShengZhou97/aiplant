// M7（小鸟：拍照时间表、和控制板的连接）的测试
#pragma once
#include "bird_logic.h"
#include "talk_gate.h"
#include "aiplant_config.h"

static void check(const char* name, bool ok);

static void testPhoto() {
  PhotoSchedule p;
  check("拍照：关灯时整点不拍", !p.due(8 * 60, false));
  check("拍照：开灯时整点拍（Q9）", p.due(9 * 60, true));
  check("拍照：同一个整点只拍一次", !p.due(9 * 60, true));
  check("拍照：不是整点不拍", !p.due(9 * 60 + 30, true));
  check("拍照：下一个整点再拍", p.due(10 * 60, true));
}

static void testLink() {
  LinkWatch w; TalkGate g;
  const uint32_t T = cfg::LINK_TIMEOUT_MS;
  check("连接：还没听到控制板 = 断", !w.ok(1000, true, T));
  w.boxState(true, 1000);
  check("连接：控制板 online = 连着", w.ok(2000, true, T));
  check("连接：小鸟自己 MQTT 断了 = 断", !w.ok(2000, false, T));
  w.heard(20000);
  check("连接：一直收到遥测 = 连着", w.ok(20000 + T - 1, true, T));
  check("连接：超时收不到 = 断", !w.ok(20000 + T, true, T));
  w.heard(50000); w.boxState(false, 50001);
  check("连接：收到控制板 offline（遗嘱）= 马上断", !w.ok(50002, true, T));
  // 和录音闸门连起来（S22）
  LinkWatch w2; w2.boxState(true, 0);
  g.start(0);
  check("录音：连着、刚开始 → 听", g.update(1000, w2.ok(1000, true, T), cfg::TALK_MAX_MS));
  w2.boxState(false, 2000);
  check("录音：控制板掉线 → 马上停（S22）", !g.update(2000, w2.ok(2000, true, T), cfg::TALK_MAX_MS));
}
