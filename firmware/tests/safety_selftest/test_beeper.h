// 蜂鸣器响法的自测（F28、S13）
#pragma once
#include "beeper.h"

// 从 t 开始跑 ms 毫秒，返回响了多少毫秒
static uint32_t beepMs(Beeper& b, uint32_t& t, uint32_t ms, bool alarm, uint32_t f, bool heat = false) {
  uint32_t on = 0;
  for (uint32_t i = 0; i < ms; i += 5, t += 5) if (b.step(t, alarm, f, heat) != Beeper::OFF) on += 5;
  return on;
}
template <class F> static void testBeeperWith(F check) {
  const uint32_t bad[] = {F_LEAK, F_AIR_OVERTEMP, F_WATER_OVERTEMP, F_PUMP_TIMEOUT, F_AIR_SENSOR, F_WATER_SENSOR, F_EXPANDER};
  bool all = true;
  for (uint32_t f : bad) { Beeper b; uint32_t t = 1000; beepMs(b, t, 3000, false, 0); all &= beepMs(b, t, 70000, true, f) == 70000; }
  check("F28 危险故障：每一种都一直响", all);
  { Beeper b; uint32_t t = 1000; check("F28 漏水 + 缺水 → 一直响", beepMs(b, t, 70000, true, F_LEAK | F_WATER_LOW) == 70000); }
  { Beeper b; uint32_t t = 1000; b.play(tunes::WILLIAM_TELL, t);
    bool cut = beepMs(b, t, 1000, true, F_LEAK) == 1000;
    check("F28 放曲子时漏水 → 立刻长响，曲子取消", cut && !b.playing()); }
  { Beeper b; uint32_t t = 1000;
    uint32_t a = beepMs(b, t, 1000, true, F_WATER_LOW), c = beepMs(b, t, 58000, true, F_WATER_LOW), d = beepMs(b, t, 2000, true, F_WATER_LOW);
    check("F28 缺水 → 马上滴滴，中间安静，一分钟后再滴滴", a == 120 && c == 0 && d == 120); }
  { Beeper b; uint32_t t = 1000; beepMs(b, t, 5000, true, F_WATER_LOW);
    check("F28 又来一个不急的故障 → 马上滴滴", beepMs(b, t, 1000, true, F_WATER_LOW | F_FAN_STOP) == 120); }
  { Beeper b; uint32_t t = 1000; beepMs(b, t, 1000, false, 0, true);
    check("F28 刚加热过，风扇停 → 一直响，10 分钟后也不变", beepMs(b, t, 600000, true, F_FAN_STOP) == 600000); }
  { Beeper b; uint32_t t = 1000; beepMs(b, t, 1000, false, 0, true); beepMs(b, t, 301000, false, 0);
    check("F28 停止加热 5 分钟后风扇停 → 只滴滴", beepMs(b, t, 1000, true, F_FAN_STOP) == 120); }
  { Beeper b; uint32_t t = 1000; b.play(tunes::WILLIAM_TELL, t); beepMs(b, t, 1000, true, F_AIR_SENSOR);
    check("开机头 3 秒传感器还没读到 → 不打断开机曲", b.playing());
    beepMs(b, t, 2000, true, F_AIR_SENSOR);
    check("F28 3 秒后还读不到 → 一直响", beepMs(b, t, 5000, true, F_AIR_SENSOR) == 5000); }
  { Beeper b; uint32_t t = 1000; check("F28 开机头 3 秒漏水 → 照样马上长响", beepMs(b, t, 3000, true, F_LEAK | F_AIR_SENSOR) == 3000); }
  { Beeper b; uint32_t t = 1000; check("S13 静音 → 不响", beepMs(b, t, 70000, false, F_LEAK | F_WATER_LOW) == 0); }
  { Beeper b; uint32_t t = 1000; b.play(tunes::WILLIAM_TELL, t); beepMs(b, t, 10000, false, 0);
    check("开机曲会放完，放完就安静", !b.playing() && beepMs(b, t, 5000, false, 0) == 0); }
  { Beeper b; uint32_t t = 0xFFFFFF00u; b.play(tunes::WILLIAM_TELL, t); beepMs(b, t, 10000, false, 0);
    check("millis 绕回 0 时曲子照样放完", !b.playing()); }
}
