// 最小 MQTT 3.1.1 客户端的“打包 / 拆包”部分（M5，课程第 26、33 课）
//
// 为什么自己写：只用到 CONNECT、PUBLISH（QoS 0）、SUBSCRIBE、PING 这几种包，
// 一共一百多行；自己写不用下载库，而且每个字节都能对着协议文档测试。
// 出处：OASIS MQTT Version 3.1.1 标准（2014）第 2、3 章。
//
// 纯逻辑：只把参数变成字节、把字节变回参数，不碰网络。网络收发在 control/net.cpp。

#pragma once
#include <stdint.h>
#include <stddef.h>

namespace mqtt {

enum Type : uint8_t {   // 固定头第一个字节的高 4 位（标准 2.2.1）
  CONNECT = 1, CONNACK = 2, PUBLISH = 3, SUBSCRIBE = 8, SUBACK = 9, PINGREQ = 12, PINGRESP = 13, DISCONNECT = 14,
};

// “剩余长度”编码：每字节 7 位，最高位 = 后面还有（标准 2.2.3）。返回用了几个字节
size_t encodeLength(uint32_t len, uint8_t* out);
// 解码：buf 里够不够一个完整的包？够就返回整个包的长度（固定头 + 剩余），不够返回 0；格式坏了返回 SIZE_MAX
size_t packetSize(const uint8_t* buf, size_t len);

struct Will { const char* topic; const char* message; bool retain; };

// 下面每个 build 函数：写进 out（最多 cap 字节），返回长度；放不下返回 0
size_t buildConnect(uint8_t* out, size_t cap, const char* client_id, uint16_t keepalive_s, const Will* will);
size_t buildPublish(uint8_t* out, size_t cap, const char* topic, const uint8_t* payload, size_t n, bool retain);
size_t buildSubscribe(uint8_t* out, size_t cap, uint16_t packet_id, const char* topic);
size_t buildPing(uint8_t* out, size_t cap);
size_t buildDisconnect(uint8_t* out, size_t cap);

// 拆 CONNACK：返回码 0 = 接受（标准 3.2.2.3）。不是 CONNACK 返回 -1
int parseConnack(const uint8_t* pkt, size_t n);
// 拆 PUBLISH（只支持 QoS 0）：topic、payload 指向 pkt 内部，不复制
bool parsePublish(const uint8_t* pkt, size_t n, const char*& topic, size_t& topic_len, const uint8_t*& payload, size_t& payload_len);

inline Type typeOf(const uint8_t* pkt) { return (Type)(pkt[0] >> 4); }

}  // namespace mqtt
