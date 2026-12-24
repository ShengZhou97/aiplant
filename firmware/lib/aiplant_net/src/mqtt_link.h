// 两块板共用的联网任务（M5）：Wi-Fi + 自己写的最小 MQTT 客户端 + 联网对时。
//
// 跑在核 0 的单独任务里；主循环通过两个队列和它说话（发：outQ；收：inQ），谁也不等谁。
// 断线自动重连，重连间隔越来越长（1、2、4…最多 60 秒），免得一直狂连（课程第 25 课）。

#pragma once
#include <stdint.h>
#include <stddef.h>

namespace aiplink {

constexpr size_t MAX_TOPIC = 64, MAX_PAYLOAD = 768, MAX_SUBS = 6;

struct Config {
  const char* ssid = nullptr;
  const char* pass = nullptr;
  const char* host = nullptr;
  uint16_t port = 1883;
  const char* client_id = nullptr;
  const char* state_topic = nullptr;   // 遗嘱：掉线时电脑会收到这个话题 = "offline"；连上时我们发 "online"（C6）
  const char* subs[MAX_SUBS] = {};
  int nsubs = 0;
  const char* tz = "UTC0";
  const char* ntp = "pool.ntp.org";
  uint16_t keepalive_s = 30;           // 临时：30 秒没动静就发 PING；电脑 45 秒收不到就判我们掉线
};

struct Msg { char topic[MAX_TOPIC]; uint16_t len; char payload[MAX_PAYLOAD]; };

bool begin(const Config& c);   // 启动任务；配置不全返回 false
bool publish(const char* topic, const char* payload, size_t n, bool retain = false);   // 放进队列就返回
bool receive(Msg& m);          // 取一条收到的消息
bool wifiOk();
bool mqttOk();
bool localMinute(uint16_t& minute);   // NTP 对时成功后，当地时间是一天中第几分钟
bool localDate(int& month, int& day, int& wday);   // 当地日期：月 1–12、日、星期（0 = 周日）

}  // namespace aiplink
