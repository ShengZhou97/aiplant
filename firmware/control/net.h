// 联网（M5）：Wi-Fi + MQTT，跑在 ESP32 的另一个核上（课程第 33 课）。
//
// 为什么单独一个任务：连 Wi-Fi、连电脑都可能卡好几秒。如果放在主循环里，
// 这几秒没人看风扇、没人管加热。所以主循环（核 1）只管控制和安全，
// 网络任务（核 0）只管收发，两边用“队列”传消息，谁也不等谁。

#pragma once
#include <stdint.h>
#include <stddef.h>

namespace net {

enum class Kind : uint8_t { RECIPE, CMD, OUTDOOR, BIRD_STATE, SCHEDULE, NOTE };
struct InMsg { Kind kind; uint16_t len; char payload[512]; };

// 启动网络任务。没有 secrets.h 就什么都不做，返回 false
bool begin();
bool enabled();

// 主循环用：发消息（放进队列就返回，不等）。suffix 是话题最后一段，比如 "telemetry"
bool send(const char* suffix, const char* payload, size_t n, bool retain = false);
bool sendToBird(const char* suffix, const char* payload, size_t n);
// 主循环用：取一条收到的消息，没有就返回 false
bool receive(InMsg& m);

bool wifiOk();
bool mqttOk();
// 联网对时拿到的“当地时间是一天中第几分钟”。还没对上返回 false
bool localMinute(uint16_t& minute);
bool localDate(int& month, int& day, int& wday);

const char* deviceId();

}  // namespace net
