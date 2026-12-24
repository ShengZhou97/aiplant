// 拍照（M7，F40、Q9）：最大分辨率 JPEG，用 HTTP POST 发给电脑（C7：大文件不走 MQTT）。
// 用的是 Arduino 框架自带的 esp32-camera 组件（esp_camera.h），不用另外下载。

#include "camera.h"
#include <Arduino.h>
#include <esp_camera.h>
#include <HTTPClient.h>
#include "cam_pins.h"

namespace cam {

static bool ready = false;

bool begin() {
  if (!psramFound()) { Serial.println("没有 PSRAM：拍不了最大分辨率（检查 platformio.ini 的 memory_type）"); return false; }
  camera_config_t c = {};
  c.pin_pwdn = campin::PWDN;   c.pin_reset = campin::RESET;  c.pin_xclk = campin::XCLK;
  // SCCB（摄像头的设置线）和音频芯片、扩展芯片是同一对线（GPIO 8、7）。main 里已经用 Wire 开了这条 I²C（0 号），
  // 这里让摄像头直接借用 0 号（pin = -1 + sccb_i2c_port = 0），免得两套 I²C 抢同一对线。
  // 和微雪例程 02 不同：例程是再开一套。到货如果摄像头初始化失败，先试改回 campin::SIOD / SIOC。
  c.pin_sccb_sda = -1; c.pin_sccb_scl = -1; c.sccb_i2c_port = 0;
  c.pin_d0 = campin::D0; c.pin_d1 = campin::D1; c.pin_d2 = campin::D2; c.pin_d3 = campin::D3;
  c.pin_d4 = campin::D4; c.pin_d5 = campin::D5; c.pin_d6 = campin::D6; c.pin_d7 = campin::D7;
  c.pin_vsync = campin::VSYNC; c.pin_href = campin::HREF; c.pin_pclk = campin::PCLK;
  c.xclk_freq_hz = 20000000;            // 微雪例程 02_CameraWebServer：config.xclk_freq_hz = 20000000
  c.ledc_timer = LEDC_TIMER_0; c.ledc_channel = LEDC_CHANNEL_0;
  c.pixel_format = PIXFORMAT_JPEG;
  c.frame_size = FRAMESIZE_QSXGA;       // 2592×1944：OV5640 最大（Q9 人定：最大分辨率）
  c.jpeg_quality = 10;                  // 临时：0–63，越小越清楚、文件越大。到货看照片大小再调
  c.fb_count = 1;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;     // 拿最新的一帧，不拿缓存里的旧照片
  esp_err_t e = esp_camera_init(&c);
  ready = e == ESP_OK;
  Serial.printf("摄像头初始化：%s（%d）\n", ready ? "好了" : "失败", (int)e);
  return ready;
}

bool ok() { return ready; }

// 拍一张并上传。会卡住几秒（拍照 + 传几百 KB），但小鸟不管安全，没关系（控制板才管）
Result shootAndUpload(const char* url) {
  if (!ready) return Result::NO_CAMERA;
  camera_fb_t* fb = esp_camera_fb_get();
  if (!fb) return Result::SHOOT_FAILED;
  Result r = Result::OK;
  if (url && url[0]) {
    HTTPClient http;
    http.setTimeout(15000);
    http.begin(url);
    http.addHeader("Content-Type", "image/jpeg");
    int code = http.POST(fb->buf, fb->len);
    http.end();
    if (code < 200 || code >= 300) r = Result::UPLOAD_FAILED;
    Serial.printf("照片 %u 字节，上传 %d\n", (unsigned)fb->len, code);
  } else {
    r = Result::UPLOAD_FAILED;
  }
  esp_camera_fb_return(fb);   // 用完一定要还，不然下一张拍不了
  return r;
}

}  // namespace cam
