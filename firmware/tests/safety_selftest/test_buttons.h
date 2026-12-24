// 两个按键和静音的自测（F27、S13、S15）
#pragma once
#include "button_logic.h"

struct BtnSum { int page = 0, mute = 0, reset = 0, talk = 0; };
static void hold(ButtonLogic& b, BtnSum& s, uint32_t& t, uint32_t ms, bool page, bool talk, bool danger = false) {
  for (uint32_t i = 0; i < ms; i += 100, t += 100) {
    ButtonLogic::Out o = b.update(page, talk, danger, t);
    s.page += o.page; s.mute += o.mute; s.reset += o.reset; s.talk += o.talk;
  }
}
template <class F> static void testButtonsWith(F check) {
  { ButtonLogic b; BtnSum s; uint32_t t = 0; hold(b, s, t, 200, true, false); int before = s.page; hold(b, s, t, 200, false, false);
    check("F27 短按左键 → 松开时翻一页", before == 0 && s.page == 1 && !s.mute && !s.reset); }
  { ButtonLogic b; BtnSum s; uint32_t t = 0; hold(b, s, t, 200, true, false, true); hold(b, s, t, 200, false, false);
    check("S13 正在长响时按左键 → 静音，不翻页", s.mute == 1 && s.page == 0); }
  { ButtonLogic b; BtnSum s; uint32_t t = 0; hold(b, s, t, 500, false, true); check("F41 按住右键 → 说话", s.talk == 5 && !s.page); }
  { ButtonLogic b; BtnSum s; uint32_t t = 0; hold(b, s, t, 300, true, false); hold(b, s, t, 6000, true, true); hold(b, s, t, 200, false, true); hold(b, s, t, 300, false, false);
    check("S15 两键按住 3 秒 → 只复位一次，不翻页、不录音", s.reset == 1 && s.page == 0 && s.talk == 0); }
  { ButtonLogic b; BtnSum s; uint32_t t = 0; hold(b, s, t, 2500, true, true); hold(b, s, t, 300, false, false);
    check("S15 只按 2.5 秒 → 不复位", s.reset == 0 && s.page == 0); }
  { ButtonLogic b; BtnSum s; uint32_t t = 0; hold(b, s, t, 2000, true, true); hold(b, s, t, 200, true, false); hold(b, s, t, 2000, true, true); hold(b, s, t, 300, false, false);
    check("S15 中途松过一个 → 重新数", s.reset == 0); }
  { ButtonLogic b; BtnSum s; uint32_t t = 0; hold(b, s, t, 4000, true, true); hold(b, s, t, 200, false, false); hold(b, s, t, 200, true, false); hold(b, s, t, 200, false, false);
    check("复位以后左键照常翻页", s.page == 1); }
  { MuteState m; m.press(F_FAN_STOP); bool a = m.update(F_FAN_STOP), c = m.update(F_FAN_STOP | F_LEAK);
    check("S13 静音后又漏水 → 重新响", a && !c); }
  { MuteState m; m.press(F_LEAK); check("S13 静音后又缺水 → 还是安静", m.update(F_LEAK | F_WATER_LOW)); }
  { MuteState m; m.press(F_LEAK | F_AIR_SENSOR); m.update(F_LEAK); check("S13 好了又坏 → 重新响", !m.update(F_LEAK | F_AIR_SENSOR)); }
  { MuteState m; m.press(F_LEAK); m.update(0); check("S13 故障全清 → 静音取消", !m.on()); }
}
