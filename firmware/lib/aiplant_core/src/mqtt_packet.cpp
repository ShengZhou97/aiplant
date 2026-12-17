#include "mqtt_packet.h"
#include <string.h>

namespace mqtt {

size_t encodeLength(uint32_t len, uint8_t* out) {
  size_t i = 0;
  do {
    uint8_t b = len % 128;
    len /= 128;
    if (len > 0) b |= 0x80;
    out[i++] = b;
  } while (len > 0 && i < 4);
  return i;
}

size_t packetSize(const uint8_t* buf, size_t len) {
  if (len < 2) return 0;
  uint32_t value = 0, mult = 1;
  size_t i = 1;
  while (true) {
    if (i >= len) return 0;                // 长度字段还没收全
    if (i > 4) return SIZE_MAX;            // 最多 4 个字节（标准 2.2.3）
    uint8_t b = buf[i++];
    value += (b & 0x7F) * mult;
    mult *= 128;
    if (!(b & 0x80)) break;
  }
  size_t total = i + value;
  return len >= total ? total : 0;
}

// 小工具：往 out 里写，记录位置，放不下就标记失败
struct W {
  uint8_t* out; size_t cap; size_t pos = 0; bool ok = true;
  W(uint8_t* o, size_t c) : out(o), cap(c) {}
  void byte(uint8_t b) { if (pos < cap) out[pos++] = b; else ok = false; }
  void u16(uint16_t v) { byte(v >> 8); byte(v & 0xFF); }
  void bytes(const uint8_t* d, size_t n) { for (size_t i = 0; i < n; i++) byte(d[i]); }
  void str(const char* s) { size_t n = strlen(s); u16((uint16_t)n); bytes((const uint8_t*)s, n); }   // 2 字节长度 + 内容（标准 1.5.3）
};

// 先算好“剩余部分”有多长，再写固定头
static size_t finish(uint8_t* out, size_t cap, uint8_t first, const uint8_t* body, size_t body_n) {
  uint8_t len[4];
  size_t ln = encodeLength((uint32_t)body_n, len);
  W w(out, cap);
  w.byte(first); w.bytes(len, ln); w.bytes(body, body_n);
  return w.ok ? w.pos : 0;
}

size_t buildConnect(uint8_t* out, size_t cap, const char* client_id, uint16_t keepalive_s, const Will* will) {
  // 可变头：协议名 "MQTT"、级别 4（= 3.1.1）、连接标志、保活秒数（标准 3.1.2）
  uint8_t body[512];
  W b(body, sizeof body);
  b.str("MQTT");
  b.byte(4);
  uint8_t flags = 0x02;                                // Clean Session
  if (will) flags |= 0x04 | (will->retain ? 0x20 : 0); // Will Flag（QoS 0）、Will Retain
  b.byte(flags);
  b.u16(keepalive_s);
  b.str(client_id);                                    // 载荷：客户端 ID，然后遗嘱话题、遗嘱内容
  if (will) { b.str(will->topic); b.str(will->message); }
  if (!b.ok) return 0;
  return finish(out, cap, CONNECT << 4, body, b.pos);
}

size_t buildPublish(uint8_t* out, size_t cap, const char* topic, const uint8_t* payload, size_t n, bool retain) {
  size_t tn = strlen(topic);
  size_t body_n = 2 + tn + n;                          // QoS 0 没有报文 ID（标准 3.3.2.2）
  uint8_t len[4];
  size_t ln = encodeLength((uint32_t)body_n, len);
  W w(out, cap);
  w.byte((PUBLISH << 4) | (retain ? 0x01 : 0));
  w.bytes(len, ln);
  w.str(topic);
  w.bytes(payload, n);
  return w.ok ? w.pos : 0;
}

size_t buildSubscribe(uint8_t* out, size_t cap, uint16_t packet_id, const char* topic) {
  uint8_t body[256];
  W b(body, sizeof body);
  b.u16(packet_id);
  b.str(topic);
  b.byte(0);                                           // 要的 QoS = 0
  if (!b.ok) return 0;
  return finish(out, cap, (SUBSCRIBE << 4) | 0x02, body, b.pos);   // SUBSCRIBE 固定头低 4 位必须是 0010（标准 3.8.1）
}

size_t buildPing(uint8_t* out, size_t cap) { if (cap < 2) return 0; out[0] = PINGREQ << 4; out[1] = 0; return 2; }
size_t buildDisconnect(uint8_t* out, size_t cap) { if (cap < 2) return 0; out[0] = DISCONNECT << 4; out[1] = 0; return 2; }

int parseConnack(const uint8_t* pkt, size_t n) {
  if (n < 4 || typeOf(pkt) != CONNACK || pkt[1] != 2) return -1;
  return pkt[3];
}

bool parsePublish(const uint8_t* pkt, size_t n, const char*& topic, size_t& topic_len, const uint8_t*& payload, size_t& payload_len) {
  if (n < 4 || typeOf(pkt) != PUBLISH) return false;
  if (pkt[0] & 0x06) return false;                     // 只收 QoS 0（我们订阅时就只要 QoS 0）
  size_t i = 1;
  while (i < n && (pkt[i] & 0x80)) i++;
  i++;                                                 // 跳过剩余长度
  if (i + 2 > n) return false;
  topic_len = ((size_t)pkt[i] << 8) | pkt[i + 1];
  i += 2;
  if (i + topic_len > n) return false;
  topic = (const char*)(pkt + i);
  i += topic_len;
  payload = pkt + i;
  payload_len = n - i;
  return true;
}

}  // namespace mqtt
