#include "messages.h"
#include "json_mini.h"
#include <string.h>
#include <stdio.h>

namespace msg {

size_t topic(char* out, size_t cap, const char* id, const char* suffix) {
  int n = snprintf(out, cap, "aiplant/%s/%s", id, suffix);
  return (n > 0 && (size_t)n < cap) ? (size_t)n : 0;
}

size_t buildTelemetry(char* out, size_t cap, const Readings& r, const Outputs& o, const Status& s) {
  JsonOut j(out, cap);
  j.integer("v", VERSION).integer("up", s.uptime_s).str("state", s.state)
   .integer("min", s.minute).integer("clock", s.clock_mode)
   .integer("faults", (long)s.faults).integer("latched", (long)s.latched);
  // 读不到的读数不发（电脑那边“没有这一项” = 读不到），比发一个假的 0 好
  if (r.air_in_ok) j.num("air_c", r.air_in_c).num("rh", r.rh_in, 0);
  if (r.air_out_ok) j.num("room_c", r.air_out_c).num("room_rh", r.rh_out, 0);
  if (r.water_ok) j.num("water_c", r.water_c, 2);
  if (r.co2_ok) j.integer("co2", (long)r.co2_ppm);
  if (r.voc_ok) j.integer("sraw_voc", r.sraw_voc).integer("sraw_nox", r.sraw_nox);
  j.boolean("water_low", r.water_low).boolean("leak", r.leak).boolean("refill_pos", r.dir_refill)
   .integer("fan_rpm", r.fan_circ_rpm).boolean("exh_spin", r.fan_exh_spinning)
   .num("lamp", o.lamp_pct, 0).num("ptc", o.ptc_pct, 0).num("heater", o.heater_pct, 0)
   .num("fan", o.fan_circ_pct, 0).num("exh", o.fan_exh_pct, 0)
   .boolean("pump", o.pump_on).boolean("air_pump", o.air_pump_on).boolean("buzzer", o.buzzer_on)
   .num("rh_limit", s.rh_limit, 0).num("topup_ml", s.topup_ml_today, 0)
   .integer("touches", s.touches_today).integer("recipe", s.recipe_version);
  return j.end();
}

size_t buildEvent(char* out, size_t cap, const char* name, uint32_t uptime_s) {
  JsonOut j(out, cap);
  j.integer("v", VERSION).integer("up", uptime_s).str("event", name);
  return j.end();
}

static bool versionOk(const char* s, size_t n) {
  float v;
  return json::getNumber(s, n, "v", v) && (int)v == VERSION;
}

bool applyRecipe(const char* s, size_t n, Recipe& cur, const char*& err) {
  if (!versionOk(s, n)) { err = "版本号不对"; return false; }
  Recipe r = cur;   // 先在副本上改，检查通过才换上去
  float f; bool b;
  if (json::getNumber(s, n, "version", f)) r.version = (uint32_t)f;
  if (json::getNumber(s, n, "air_day_c", f)) r.air_day_c = f;
  if (json::getNumber(s, n, "air_night_c", f)) r.air_night_c = f;
  if (json::getNumber(s, n, "water_c", f)) r.water_c = f;
  if (json::getNumber(s, n, "light_on_min", f)) { if (f < 0) { err = "开灯时间不对"; return false; } r.light_on_min = (uint16_t)f; }
  if (json::getNumber(s, n, "light_duration_min", f)) { if (f < 0) { err = "开灯时长不对"; return false; } r.light_duration_min = (uint16_t)f; }
  if (json::getNumber(s, n, "lamp_pct", f)) r.lamp_pct = f;
  if (json::getNumber(s, n, "rh_max_pct", f)) r.rh_max_pct = f;
  if (json::getNumber(s, n, "rh_alarm_low_pct", f)) r.rh_alarm_low_pct = f;
  if (json::getBool(s, n, "flowering", b)) r.flowering = b;
  if (json::getNumber(s, n, "vibrate_at_min", f)) { if (f < 0) { err = "定时不对"; return false; } r.vibrate_at_min = (uint16_t)f; }
  if (json::getNumber(s, n, "vibrate_s", f)) { if (f < 0) { err = "振动秒数不对"; return false; } r.vibrate_s = (uint16_t)f; }
  if (json::getNumber(s, n, "topup_at_min", f)) { if (f < 0) { err = "定时不对"; return false; } r.topup_at_min = (uint16_t)f; }
  err = validateRecipe(r);
  if (err[0]) return false;
  cur = r;
  return true;
}

Command parseCommand(const char* s, size_t n) {
  Command c;
  char name[24];
  if (!versionOk(s, n) || !json::getString(s, n, "cmd", name, sizeof name)) { c.cmd = Cmd::UNKNOWN; return c; }
  float f; bool b;
  if (!strcmp(name, "topup")) c.cmd = Cmd::TOPUP;
  else if (!strcmp(name, "drain_confirm")) c.cmd = Cmd::DRAIN_CONFIRM;
  else if (!strcmp(name, "mute")) c.cmd = Cmd::MUTE;
  else if (!strcmp(name, "talk_start")) c.cmd = Cmd::TALK_START;
  else if (!strcmp(name, "talk_stop")) c.cmd = Cmd::TALK_STOP;
  else if (!strcmp(name, "photo")) c.cmd = Cmd::PHOTO;
  else if (!strcmp(name, "time")) {
    if (json::getNumber(s, n, "minute", f) && f >= 0 && f < 1440) { c.cmd = Cmd::TIME; c.minute = (int)f; }
    else c.cmd = Cmd::UNKNOWN;
  } else if (!strcmp(name, "flowering")) {
    if (json::getBool(s, n, "on", b)) { c.cmd = Cmd::FLOWERING; c.flag = b; } else c.cmd = Cmd::UNKNOWN;
  } else c.cmd = Cmd::UNKNOWN;   // 注意：没有 "reset"。锁定故障只能在箱子旁边按键复位（S14，人要亲眼看过）
  return c;
}

const char* cmdName(Cmd c) {
  switch (c) {
    case Cmd::TOPUP: return "topup"; case Cmd::DRAIN_CONFIRM: return "drain_confirm"; case Cmd::TIME: return "time";
    case Cmd::FLOWERING: return "flowering"; case Cmd::MUTE: return "mute"; case Cmd::TALK_START: return "talk_start";
    case Cmd::TALK_STOP: return "talk_stop"; case Cmd::PHOTO: return "photo"; case Cmd::NONE: return "none";
    default: return "unknown";
  }
}

bool parseOutdoor(const char* s, size_t n, Outdoor& o) {
  if (!versionOk(s, n)) return false;
  Outdoor t;
  t.pm_ok = json::getNumber(s, n, "pm25", t.pm25) && t.pm25 >= 0;
  t.t_ok = json::getNumber(s, n, "t_c", t.t_c) && t.t_c > -60 && t.t_c < 60;
  if (!t.pm_ok && !t.t_ok) return false;
  t.ok = true; o = t; return true;
}

bool parseSchedule(const char* s, size_t n, Schedule& out) {
  if (!versionOk(s, n)) return false;
  Schedule t;
  const char* keys[4] = {"s1", "s2", "s3", "s4"};
  for (int i = 0; i < 4; i++)
    if (json::getString(s, n, keys[i], t.item[t.n], sizeof t.item[0]) && t.item[t.n][0]) t.n++;
  out = t;   // 空日程也接受（表示“今天没有”）
  return true;
}

bool parseNote(const char* s, size_t n, Note& out) {
  if (!versionOk(s, n)) return false;
  Note t;
  if (!json::getString(s, n, "text", t.text, sizeof t.text)) return false;
  float ttl;
  if (json::getNumber(s, n, "ttl_s", ttl)) { if (ttl < 0 || ttl > 86400) return false; t.ttl_s = (uint32_t)ttl; }
  json::getBool(s, n, "celebrate", t.celebrate);
  out = t; return true;
}

}  // namespace msg
