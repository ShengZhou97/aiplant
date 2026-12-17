// 控制板这边的联网：决定订阅哪些话题、把收到的话题翻译成“哪一类消息”。
// 真正的收发在 lib/aiplant_net/src/mqtt_link.cpp（两块板共用）。

#include "net.h"
#include <Arduino.h>
#include <string.h>
#include "mqtt_link.h"
#include "messages.h"
#include "ota.h"

#if __has_include("secrets.h")
#include "secrets.h"
#define AIPLANT_HAS_SECRETS 1
#else
#define AIPLANT_HAS_SECRETS 0
#endif

namespace net {

static bool enabled_ = false;
static char tRecipe[48], tCmd[48], tOutdoor[48], tBirdState[48], tSchedule[48], tNote[48];
__attribute__((unused)) static char tState[48];   // 没有 secrets.h 时用不到

#if AIPLANT_HAS_SECRETS
const char* deviceId() { return AIPLANT_DEVICE_ID; }
#else
const char* deviceId() { return "box1"; }
#endif

bool begin() {
#if AIPLANT_HAS_SECRETS
  msg::topic(tRecipe, sizeof tRecipe, AIPLANT_DEVICE_ID, "recipe");
  msg::topic(tCmd, sizeof tCmd, AIPLANT_DEVICE_ID, "cmd");
  msg::topic(tOutdoor, sizeof tOutdoor, AIPLANT_DEVICE_ID, "outdoor");
  msg::topic(tState, sizeof tState, AIPLANT_DEVICE_ID, "state");
  msg::topic(tBirdState, sizeof tBirdState, AIPLANT_BIRD_ID, "state");
  msg::topic(tSchedule, sizeof tSchedule, AIPLANT_DEVICE_ID, "schedule");
  msg::topic(tNote, sizeof tNote, AIPLANT_DEVICE_ID, "note");
  aiplink::Config c;
  c.ssid = AIPLANT_WIFI_SSID; c.pass = AIPLANT_WIFI_PASS;
  c.host = AIPLANT_MQTT_HOST; c.port = AIPLANT_MQTT_PORT;
  c.client_id = AIPLANT_DEVICE_ID;
  c.state_topic = tState;
  c.subs[0] = tRecipe; c.subs[1] = tCmd; c.subs[2] = tOutdoor; c.subs[3] = tBirdState; c.subs[4] = tSchedule; c.subs[5] = tNote; c.nsubs = 6;
  c.tz = AIPLANT_TZ; c.ntp = AIPLANT_NTP_SERVER;
  enabled_ = aiplink::begin(c);
#ifdef AIPLANT_OTA_PASS
  if (enabled_) ota::begin(AIPLANT_DEVICE_ID, AIPLANT_OTA_PASS);
#endif
#else
  Serial.println("没有 control/secrets.h：不联网（照样控温）。要联网就照 secrets.example.h 建一个");
#endif
  return enabled_;
}

bool enabled() { return enabled_; }
bool wifiOk() { return enabled_ && aiplink::wifiOk(); }
bool mqttOk() { return enabled_ && aiplink::mqttOk(); }
bool localMinute(uint16_t& m) { return enabled_ && aiplink::localMinute(m); }
bool localDate(int& mo, int& d, int& w) { return enabled_ && aiplink::localDate(mo, d, w); }

bool send(const char* suffix, const char* payload, size_t n, bool retain) {
  if (!enabled_) return false;
  char t[48];
  if (!msg::topic(t, sizeof t, deviceId(), suffix)) return false;
  return aiplink::publish(t, payload, n, retain);
}

bool sendToBird(const char* suffix, const char* payload, size_t n) {
#if AIPLANT_HAS_SECRETS
  if (!enabled_) return false;
  char t[48];
  if (!msg::topic(t, sizeof t, AIPLANT_BIRD_ID, suffix)) return false;
  return aiplink::publish(t, payload, n, false);
#else
  (void)suffix; (void)payload; (void)n;
  return false;
#endif
}

bool receive(InMsg& m) {
  if (!enabled_) return false;
  static aiplink::Msg raw;
  if (!aiplink::receive(raw)) return false;
  if (!strcmp(raw.topic, tRecipe)) m.kind = Kind::RECIPE;
  else if (!strcmp(raw.topic, tCmd)) m.kind = Kind::CMD;
  else if (!strcmp(raw.topic, tOutdoor)) m.kind = Kind::OUTDOOR;
  else if (!strcmp(raw.topic, tBirdState)) m.kind = Kind::BIRD_STATE;
  else if (!strcmp(raw.topic, tSchedule)) m.kind = Kind::SCHEDULE;
  else if (!strcmp(raw.topic, tNote)) m.kind = Kind::NOTE;
  else return false;
  size_t n = raw.len < sizeof m.payload - 1 ? raw.len : sizeof m.payload - 1;
  memcpy(m.payload, raw.payload, n); m.payload[n] = 0; m.len = (uint16_t)n;
  return true;
}

}  // namespace net
