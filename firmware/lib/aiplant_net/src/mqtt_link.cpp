#include "mqtt_link.h"
#include <Arduino.h>
#include <WiFi.h>
#include <time.h>
#include <string.h>
#include "mqtt_packet.h"

namespace aiplink {

static Config cfg_;
static QueueHandle_t outQ = nullptr, inQ = nullptr;
static volatile bool wifi_ok = false, mqtt_ok = false;
static WiFiClient tcp;

struct Out { char topic[MAX_TOPIC]; uint16_t len; bool retain; char payload[MAX_PAYLOAD]; };

bool wifiOk() { return wifi_ok; }
bool mqttOk() { return mqtt_ok; }

bool publish(const char* topic, const char* payload, size_t n, bool retain) {
  if (!outQ || strlen(topic) >= MAX_TOPIC || n > MAX_PAYLOAD) return false;
  static Out o;   // 只在主循环一个任务里调用，用静态变量省栈
  strncpy(o.topic, topic, MAX_TOPIC);
  memcpy(o.payload, payload, n);
  o.len = (uint16_t)n; o.retain = retain;
  return xQueueSend(outQ, &o, 0) == pdTRUE;   // 队列满了就丢（不等）：遥测丢一条没关系
}

bool receive(Msg& m) { return inQ && xQueueReceive(inQ, &m, 0) == pdTRUE; }

bool localMinute(uint16_t& minute) {
  time_t t = time(nullptr);
  if (t < 1700000000) return false;   // 还没对上时（开机时钟从 1970 年开始）
  struct tm lt;
  localtime_r(&t, &lt);
  minute = (uint16_t)(lt.tm_hour * 60 + lt.tm_min);
  return true;
}

bool localDate(int& month, int& day, int& wday) {
  time_t t = time(nullptr);
  if (t < 1700000000) return false;
  struct tm lt;
  localtime_r(&t, &lt);
  month = lt.tm_mon + 1; day = lt.tm_mday; wday = lt.tm_wday;
  return true;
}

// ---------- 网络任务里用的 ----------
static uint8_t txbuf[MAX_TOPIC + MAX_PAYLOAD + 16];
static uint8_t rxbuf[MAX_TOPIC + MAX_PAYLOAD + 16];
static size_t rxlen = 0;

static bool sendRaw(const uint8_t* d, size_t n) { return n && tcp.write(d, n) == n; }

static bool mqttConnect() {
  if (!tcp.connect(cfg_.host, cfg_.port, 3000)) return false;
  mqtt::Will will{cfg_.state_topic, "offline", true};
  size_t n = mqtt::buildConnect(txbuf, sizeof txbuf, cfg_.client_id, cfg_.keepalive_s, cfg_.state_topic ? &will : nullptr);
  if (!sendRaw(txbuf, n)) { tcp.stop(); return false; }
  // 等 CONNACK（最多 3 秒；这是网络任务，等一会儿不影响控制）
  uint32_t t0 = millis(); size_t got = 0; uint8_t ack[4];
  while (got < 4 && millis() - t0 < 3000) { if (tcp.available()) ack[got++] = tcp.read(); else vTaskDelay(10); }
  if (got < 4 || mqtt::parseConnack(ack, 4) != 0) { tcp.stop(); return false; }
  for (int i = 0; i < cfg_.nsubs; i++) {
    n = mqtt::buildSubscribe(txbuf, sizeof txbuf, (uint16_t)(i + 1), cfg_.subs[i]);
    sendRaw(txbuf, n);
  }
  if (cfg_.state_topic) {
    n = mqtt::buildPublish(txbuf, sizeof txbuf, cfg_.state_topic, (const uint8_t*)"online", 6, true);
    sendRaw(txbuf, n);
  }
  rxlen = 0;
  return true;
}

static void handlePacket(const uint8_t* p, size_t n) {
  if (mqtt::typeOf(p) != mqtt::PUBLISH) return;   // SUBACK、PINGRESP 不用处理
  const char* topic; size_t tl; const uint8_t* pl; size_t pn;
  if (!mqtt::parsePublish(p, n, topic, tl, pl, pn) || tl >= MAX_TOPIC || pn >= MAX_PAYLOAD) return;
  static Msg m;
  memcpy(m.topic, topic, tl); m.topic[tl] = 0;
  memcpy(m.payload, pl, pn); m.payload[pn] = 0;
  m.len = (uint16_t)pn;
  xQueueSend(inQ, &m, 0);
}

static void task(void*) {
  uint32_t backoff = 1000, nextTry = 0, lastRx = 0, lastPing = 0;
  bool wifiStarted = false, ntpStarted = false;
  for (;;) {
    uint32_t now = millis();
    wifi_ok = WiFi.status() == WL_CONNECTED;
    if (!wifi_ok) {
      mqtt_ok = false;
      if (!wifiStarted || (int32_t)(now - nextTry) >= 0) {
        WiFi.disconnect(); WiFi.begin(cfg_.ssid, cfg_.pass);
        wifiStarted = true; nextTry = now + 15000;   // 15 秒连不上再重来
      }
      vTaskDelay(200);
      continue;
    }
    if (!ntpStarted) { configTzTime(cfg_.tz, cfg_.ntp); ntpStarted = true; }

    if (!mqtt_ok) {
      if ((int32_t)(now - nextTry) >= 0) {
        mqtt_ok = mqttConnect();
        if (mqtt_ok) { backoff = 1000; lastRx = lastPing = millis(); }
        else { nextTry = millis() + backoff; backoff = backoff * 2 > 60000 ? 60000 : backoff * 2; }
      }
      vTaskDelay(100);
      continue;
    }

    // 收：攒字节，凑够一个完整包就处理
    while (tcp.available() && rxlen < sizeof rxbuf) { rxbuf[rxlen++] = tcp.read(); lastRx = millis(); }
    for (;;) {
      size_t sz = mqtt::packetSize(rxbuf, rxlen);
      if (sz == 0) { if (rxlen == sizeof rxbuf) rxlen = 0; break; }   // 不完整：等更多；缓冲区满了还不完整 = 太大，丢掉
      if (sz == SIZE_MAX || sz > rxlen) { rxlen = 0; break; }
      handlePacket(rxbuf, sz);
      memmove(rxbuf, rxbuf + sz, rxlen - sz); rxlen -= sz;
    }
    // 发：把队列里的都发掉
    static Out o;
    while (xQueueReceive(outQ, &o, 0) == pdTRUE) {
      size_t n = mqtt::buildPublish(txbuf, sizeof txbuf, o.topic, (const uint8_t*)o.payload, o.len, o.retain);
      if (!sendRaw(txbuf, n)) { mqtt_ok = false; break; }
    }
    // 保活：一半时间没发过就 PING；1.5 倍时间没收到任何东西 = 断了
    now = millis();
    if (now - lastPing > cfg_.keepalive_s * 500UL) { size_t n = mqtt::buildPing(txbuf, sizeof txbuf); sendRaw(txbuf, n); lastPing = now; }
    if (!tcp.connected() || now - lastRx > cfg_.keepalive_s * 1500UL) { tcp.stop(); mqtt_ok = false; nextTry = now + backoff; }
    vTaskDelay(20);
  }
}

bool begin(const Config& c) {
  if (!c.ssid || !c.host || !c.client_id) return false;
  cfg_ = c;
  outQ = xQueueCreate(6, sizeof(Out));
  inQ = xQueueCreate(4, sizeof(Msg));
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(false);   // 重连由我们自己管（带退避）
  xTaskCreatePinnedToCore(task, "net", 8192, nullptr, 1, nullptr, 0);   // 核 0；主循环在核 1
  return true;
}

}  // namespace aiplink
