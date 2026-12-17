// aiplant 小鸟（摄像头板）固件 —— M1 骨架
//
// 板子：微雪 ESP32-S3-CAM-OV5640（ESP32-S3R8，8MB PSRAM + 16MB Flash）。
// 现在只有：不卡住的主循环、看门狗、录音闸门（隐私规则 S20–S22）。
// 还没有的：
//   - 摄像头：引脚和 PSRAM 设置**待查**，到货后照微雪官方例程 02_CameraWebServer 配，不凭记忆写。
//   - 麦克风 / 喇叭（ES8311 + NS4150B）：同上，照官方例程。
//   - Wi-Fi、MQTT（M5）：现在用串口命令假装“控制板发来的消息”。

#include <Arduino.h>
#include <esp_task_wdt.h>
#include "talk_gate.h"
#include "aiplant_config.h"

static TalkGate gate;
static uint32_t lastHeartbeat = 0;   // 最近一次收到控制板心跳的时间
static bool wasListening = false;

static void watchdogBegin() {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  esp_task_wdt_config_t c = {};
  c.timeout_ms = cfg::WDT_TIMEOUT_S * 1000;
  c.idle_core_mask = 0;
  c.trigger_panic = true;
  esp_task_wdt_reconfigure(&c);
#else
  esp_task_wdt_init(cfg::WDT_TIMEOUT_S, true);
#endif
  esp_task_wdt_add(NULL);
}

static void handleSerial(uint32_t now) {
  while (Serial.available()) {
    char c = Serial.read();
    switch (c) {
      case 'h': lastHeartbeat = now; Serial.println("收到控制板心跳"); break;
      case 's': lastHeartbeat = now; gate.start(now); Serial.println("控制板：开始听"); break;
      case 'x': gate.stop(); Serial.println("控制板：停止"); break;
      case '\n': case '\r': break;
      default: Serial.println("命令：h 心跳  s 开始听（同时算一次心跳）  x 停止");
    }
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n=== aiplant 小鸟 ===");
  Serial.println("默认不听。只有控制板说开始、并且没超过 30 秒、并且一直连着，才会听。");
  watchdogBegin();
}

void loop() {
  uint32_t now = millis();
  handleSerial(now);

  bool linkOk = (now - lastHeartbeat) < cfg::LINK_TIMEOUT_MS;
  bool listening = gate.update(now, linkOk, cfg::TALK_MAX_MS);
  if (listening != wasListening) {
    Serial.println(listening ? ">>> 开始录音" : ">>> 停止录音");
    wasListening = listening;
  }
  // M7：listening 为真时才打开麦克风采集；现在只打印

  esp_task_wdt_reset();
}
