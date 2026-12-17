#include "ota.h"
#include <Arduino.h>
#include <WiFi.h>
#include <ArduinoOTA.h>
#include <esp_ota_ops.h>

// 让 Arduino 开机时**不要**自动把新程序标成“好的”，由我们试用期满后再标（框架里的弱函数，见 esp32-hal-misc.c）。
// 一定要 extern "C"：框架是用 C 写的，C++ 会把名字改成 _Z19verifyRollbackLaterv，对不上，框架就还用它自己的（课程第 37 课）
extern "C" bool verifyRollbackLater() { return true; }

namespace ota {

static volatile bool active_ = false;
static char host_[32], pass_[64];

static void task(void*) {
  bool started = false;
  for (;;) {
    if (WiFi.status() == WL_CONNECTED) {
      if (!started) {
        ArduinoOTA.setHostname(host_);
        ArduinoOTA.setPassword(pass_);
        ArduinoOTA.setRebootOnSuccess(true);
        ArduinoOTA.onStart([]() { active_ = true; Serial.println("[OTA] 开始接收新程序"); });
        ArduinoOTA.onEnd([]() { Serial.println("[OTA] 收完，重启后进入试用期"); });
        ArduinoOTA.onError([](ota_error_t e) { active_ = false; Serial.printf("[OTA] 失败 %d，继续用旧程序\n", (int)e); });
        ArduinoOTA.begin();
        started = true;
        Serial.printf("[OTA] 等待升级：%s.local\n", host_);
      }
      ArduinoOTA.handle();
    }
    vTaskDelay(pdMS_TO_TICKS(50));
  }
}

bool begin(const char* hostname, const char* password) {
  if (!password || !password[0]) { Serial.println("[OTA] 没设密码，不开无线升级"); return false; }
  snprintf(host_, sizeof host_, "%s", hostname);
  snprintf(pass_, sizeof pass_, "%s", password);
  return xTaskCreatePinnedToCore(task, "ota", 6144, nullptr, 1, nullptr, 0) == pdPASS;
}

bool active() { return active_; }

bool pendingVerify() {
  esp_ota_img_states_t st;
  const esp_partition_t* run = esp_ota_get_running_partition();
  return run && esp_ota_get_state_partition(run, &st) == ESP_OK && st == ESP_OTA_IMG_PENDING_VERIFY;
}

void tick(uint32_t uptime_ms, OtaGuard& guard, bool net_required) {
  static bool done = false;
  if (done) return;
  if (!pendingVerify()) { done = true; return; }   // 不是刚升级完（比如用 USB 刷的），什么都不用做
  switch (guard.check(uptime_ms, net_required)) {
    case OtaGuard::Verdict::VALID:
      esp_ota_mark_app_valid_cancel_rollback();
      Serial.println("[OTA] 新程序试用合格，以后就用它");
      done = true;
      break;
    case OtaGuard::Verdict::ROLLBACK:
      Serial.println("[OTA] 新程序 5 分钟没通过检查，回到旧程序");
      delay(100);
      esp_ota_mark_app_invalid_rollback_and_reboot();
      break;
    case OtaGuard::Verdict::WAIT: break;
  }
}

}  // namespace ota
