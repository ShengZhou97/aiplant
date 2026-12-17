// aiplant 小鸟（摄像头板）固件 —— M7
//
// 板子：微雪 ESP32-S3-CAM-OV5640（ESP32-S3R8，8MB PSRAM + 16MB Flash）。
// 做的事：
//   - 收到 {"cmd":"photo"} 就拍一张最大分辨率的照片，HTTP POST 给电脑（F40、C7）。控制板开灯时每个整点发一次。
//   - 按住说话（F41）：控制板发 talk_start / talk_stop，录音闸门决定能不能听（S20–S22）。
//   - 在 aiplant/<小鸟>/state 上报 online，掉线由遗嘱报 offline（C6）。
// 还没有的（待查，到货照微雪例程做，不凭记忆写）：
//   - 麦克风（ES7210）和喇叭（ES8311 + 功放）的驱动；功放使能和摄像头 PWDN 在板上扩展芯片上。
//   - 现在 listening 为真时只打印，不真的录音。

#include <Arduino.h>
#include <esp_task_wdt.h>
#include <string.h>
#include "talk_gate.h"
#include "bird_logic.h"
#include "aiplant_config.h"
#include "mqtt_link.h"
#include "messages.h"
#include "camera.h"
#include "ota.h"

#if __has_include("secrets.h")
#include "secrets.h"
#define AIPLANT_HAS_SECRETS 1
#else
#define AIPLANT_HAS_SECRETS 0
#endif
#ifndef AIPLANT_PHOTO_URL
#define AIPLANT_PHOTO_URL ""
#endif

static TalkGate gate;
static OtaGuard otaGuard;
static LinkWatch boxLink;
static bool netOn = false, wasListening = false, photoWanted = false;
__attribute__((unused)) static char tCmd[48], tState[48], tEvent[48], tBoxState[48], tBoxTele[48];   // 没有 secrets.h 时有些用不到

static void watchdogBegin() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t c = {};
  c.timeout_ms = cfg::BIRD_WDT_TIMEOUT_S * 1000;
  c.idle_core_mask = 0;
  c.trigger_panic = true;
  esp_task_wdt_reconfigure(&c);
#else
  esp_task_wdt_init(cfg::BIRD_WDT_TIMEOUT_S, true);
#endif
  esp_task_wdt_add(NULL);
}

static void event(const char* name) {
  if (!netOn) return;
  char b[96];
  int n = snprintf(b, sizeof b, "{\"v\":%d,\"up\":%lu,\"event\":\"%s\"}", msg::VERSION, (unsigned long)(millis() / 1000), name);
  aiplink::publish(tEvent, b, n);
}

static void netBegin() {
#if AIPLANT_HAS_SECRETS
  msg::topic(tCmd, sizeof tCmd, AIPLANT_BIRD_ID, "cmd");
  msg::topic(tState, sizeof tState, AIPLANT_BIRD_ID, "state");
  msg::topic(tEvent, sizeof tEvent, AIPLANT_BIRD_ID, "event");
  msg::topic(tBoxState, sizeof tBoxState, AIPLANT_DEVICE_ID, "state");
  msg::topic(tBoxTele, sizeof tBoxTele, AIPLANT_DEVICE_ID, "telemetry");
  aiplink::Config c;
  c.ssid = AIPLANT_WIFI_SSID; c.pass = AIPLANT_WIFI_PASS;
  c.host = AIPLANT_MQTT_HOST; c.port = AIPLANT_MQTT_PORT;
  c.client_id = AIPLANT_BIRD_ID; c.state_topic = tState;
  c.subs[0] = tCmd; c.subs[1] = tBoxState; c.subs[2] = tBoxTele; c.nsubs = 3;
  c.tz = AIPLANT_TZ; c.ntp = AIPLANT_NTP_SERVER;
  netOn = aiplink::begin(c);
#ifdef AIPLANT_OTA_PASS
  if (netOn) ota::begin(AIPLANT_BIRD_ID, AIPLANT_OTA_PASS);
#endif
#else
  Serial.println("没有 bird/secrets.h：不联网，只能用串口命令试（h 心跳  s 开始听  x 停  p 拍照）");
#endif
}

static void handleNet(uint32_t now) {
  static aiplink::Msg m;
  while (netOn && aiplink::receive(m)) {
    if (!strcmp(m.topic, tBoxState)) { boxLink.boxState(!strcmp(m.payload, "online"), now); continue; }
    if (!strcmp(m.topic, tBoxTele)) { boxLink.heard(now); continue; }
    if (strcmp(m.topic, tCmd) != 0) continue;
    msg::Command c = msg::parseCommand(m.payload, m.len);
    switch (c.cmd) {
      case msg::Cmd::TALK_START: boxLink.heard(now); gate.start(now); break;
      case msg::Cmd::TALK_STOP: gate.stop(); break;
      case msg::Cmd::PHOTO: photoWanted = true; break;
      default: event("cmd_unknown"); break;
    }
  }
}

static void handleSerial(uint32_t now) {
  while (Serial.available()) {
    char c = Serial.read();
    switch (c) {   // 没联网时，串口假装是控制板
      case 'h': boxLink.boxState(true, now); Serial.println("假装收到控制板心跳"); break;
      case 's': boxLink.boxState(true, now); gate.start(now); Serial.println("控制板：开始听"); break;
      case 'x': gate.stop(); Serial.println("控制板：停止"); break;
      case 'p': photoWanted = true; break;
      case '\n': case '\r': break;
      default: Serial.println("命令：h 心跳  s 开始听  x 停止  p 拍照");
    }
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== aiplant 小鸟 ===");
  Serial.println("默认不听。只有控制板说开始、没超过 30 秒、并且一直连着，才会听。");
  watchdogBegin();
  cam::begin();
  netBegin();
}

void loop() {
  uint32_t now = millis();
  handleSerial(now);
  handleNet(now);

  // 没联网的时候，串口模拟的心跳也算“连着”（只为了调试；联网后以 MQTT 为准）
  bool mqtt = netOn ? aiplink::mqttOk() : true;
  bool listening = gate.update(now, boxLink.ok(now, mqtt, cfg::LINK_TIMEOUT_MS), cfg::TALK_MAX_MS);
  if (listening != wasListening) {
    Serial.println(listening ? ">>> 开始录音" : ">>> 停止录音");
    if (!listening && wasListening) event("talk_end");
    wasListening = listening;
  }
  // 待做：listening 为真时打开 ES7210 采集，松开后把录音 HTTP POST 给电脑（驱动待查）

  if (photoWanted) {
    photoWanted = false;
    esp_task_wdt_reset();
    cam::Result r = cam::shootAndUpload(AIPLANT_PHOTO_URL);   // 会卡几秒，看门狗给小鸟留了 30 秒
    event(r == cam::Result::OK ? "photo_saved" : r == cam::Result::NO_CAMERA ? "photo_no_camera"
          : r == cam::Result::SHOOT_FAILED ? "photo_shoot_failed" : "photo_upload_failed");
  }

  // 升级后的试用期：小鸟的“传感器”就是摄像头
  if (cam::ok()) otaGuard.sawSensors();
  if (netOn && aiplink::mqttOk()) otaGuard.sawNet();
  ota::tick(now, otaGuard, netOn);

  esp_task_wdt_reset();
  delay(10);   // 小鸟不控温，不用跑那么快；让出时间给 Wi-Fi
}
