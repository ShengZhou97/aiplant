// M5（MQTT 打包、JSON、消息格式）的测试。期望字节来自 MQTT 3.1.1 标准的例子和格式说明。

#pragma once
#include "mqtt_packet.h"
#include "json_mini.h"
#include "messages.h"
#include <string.h>

static void check(const char* name, bool ok);

static bool same(const uint8_t* a, const uint8_t* b, size_t n) { return memcmp(a, b, n) == 0; }

static void testMqtt() {
  uint8_t b[64];
  // 标准 2.2.3 表 2.4：剩余长度的编码
  check("MQTT 长度 127 = 7F", mqtt::encodeLength(127, b) == 1 && b[0] == 0x7F);
  check("MQTT 长度 128 = 80 01", mqtt::encodeLength(128, b) == 2 && b[0] == 0x80 && b[1] == 0x01);
  check("MQTT 长度 16383 = FF 7F", mqtt::encodeLength(16383, b) == 2 && b[0] == 0xFF && b[1] == 0x7F);
  check("MQTT 长度 16384 = 80 80 01", mqtt::encodeLength(16384, b) == 3 && b[0] == 0x80 && b[1] == 0x80 && b[2] == 0x01);

  // CONNECT：客户端 "a"、保活 60 秒、没有遗嘱（标准 3.1）
  const uint8_t con[] = {0x10, 0x0D, 0x00, 0x04, 'M', 'Q', 'T', 'T', 0x04, 0x02, 0x00, 0x3C, 0x00, 0x01, 'a'};
  size_t n = mqtt::buildConnect(b, sizeof b, "a", 60, nullptr);
  check("MQTT CONNECT 字节对", n == sizeof con && same(b, con, n));
  mqtt::Will w{"s", "off", true};
  n = mqtt::buildConnect(b, sizeof b, "a", 60, &w);
  check("MQTT CONNECT 带遗嘱：标志 = 0x26（清会话 + 遗嘱 + 保留）", n > 0 && b[9] == 0x26);

  const uint8_t pub[] = {0x31, 0x07, 0x00, 0x03, 'a', '/', 'b', 'h', 'i'};
  n = mqtt::buildPublish(b, sizeof b, "a/b", (const uint8_t*)"hi", 2, true);
  check("MQTT PUBLISH（保留）字节对", n == sizeof pub && same(b, pub, n));
  const uint8_t sub[] = {0x82, 0x08, 0x00, 0x01, 0x00, 0x03, 'a', '/', 'b', 0x00};
  n = mqtt::buildSubscribe(b, sizeof b, 1, "a/b");
  check("MQTT SUBSCRIBE 字节对（固定头 0x82）", n == sizeof sub && same(b, sub, n));
  n = mqtt::buildPing(b, sizeof b);
  check("MQTT PINGREQ = C0 00", n == 2 && b[0] == 0xC0 && b[1] == 0x00);

  check("MQTT 包没收全 → 等", mqtt::packetSize(pub, 5) == 0);
  check("MQTT 包收全 → 知道多长", mqtt::packetSize(pub, sizeof pub) == sizeof pub);
  const char* t; size_t tl; const uint8_t* p; size_t pl;
  check("MQTT 拆 PUBLISH", mqtt::parsePublish(pub, sizeof pub, t, tl, p, pl) && tl == 3 && !strncmp(t, "a/b", 3) && pl == 2 && p[0] == 'h');
  const uint8_t ack[] = {0x20, 0x02, 0x00, 0x00};
  check("MQTT CONNACK 0 = 接受", mqtt::parseConnack(ack, 4) == 0);
  check("MQTT 缓冲区太小 → 返回 0，不写坏内存", mqtt::buildPublish(b, 5, "a/b", (const uint8_t*)"hi", 2, false) == 0);
}

static void testJson() {
  char b[128];
  JsonOut j(b, sizeof b);
  size_t n = j.integer("v", 1).num("t", 21.25f, 2).boolean("ok", true).str("s", "a\"b").end();
  check("JSON 拼：{\"v\":1,\"t\":21.25,\"ok\":true,\"s\":\"a\\\"b\"}", n > 0 && !strcmp(b, "{\"v\":1,\"t\":21.25,\"ok\":true,\"s\":\"a\\\"b\"}"));
  char small[8]; JsonOut j2(small, sizeof small);
  check("JSON 放不下 → 返回 0（不发半截）", j2.str("long", "xxxxxxxx").end() == 0);

  const char* s = "{ \"v\": 1, \"inner\": {\"t\": 99}, \"t\": 21.5, \"on\": true, \"q\": \"21\", \"name\": \"a\\\"b\" }";
  size_t sn = strlen(s);
  float f = 0; bool bo = false; char str[16];
  check("JSON 取数字（跳过嵌套里同名的 t）", json::getNumber(s, sn, "t", f) && f == 21.5f);
  check("JSON 取真假", json::getBool(s, sn, "on", bo) && bo);
  check("JSON 带引号的 \"21\" 不当数字", !json::getNumber(s, sn, "q", f));
  check("JSON 取文字（处理转义）", json::getString(s, sn, "name", str, sizeof str) && !strcmp(str, "a\"b"));
  check("JSON 没有的名字 → 取不到", !json::getNumber(s, sn, "nope", f));
  check("JSON 坏格式 → 取不到", !json::getNumber("{\"t\" 5}", 7, "t", f));
}

static void testMessages() {
  Recipe r;
  const char* err = "";
  const char* ok = "{\"v\":1,\"version\":3,\"air_day_c\":23,\"flowering\":true}";
  check("消息：配方只改出现的几项", msg::applyRecipe(ok, strlen(ok), r, err) && r.air_day_c == 23 && r.flowering && r.version == 3 && r.air_night_c == cfg::AIR_NIGHT_C);
  Recipe before = r;
  const char* bad = "{\"v\":1,\"air_day_c\":23,\"light_duration_min\":1440}";
  check("消息：有一项不合格 → 整份不改", !msg::applyRecipe(bad, strlen(bad), r, err) && r.air_day_c == before.air_day_c && r.light_duration_min == before.light_duration_min && err[0]);
  const char* v2 = "{\"v\":2,\"air_day_c\":20}";
  check("消息：版本号不对 → 不收", !msg::applyRecipe(v2, strlen(v2), r, err));
  const char* neg = "{\"v\":1,\"light_on_min\":-60}";
  check("消息：负的时间 → 不收（不会变成 65476）", !msg::applyRecipe(neg, strlen(neg), r, err));

  const char* c1 = "{\"v\":1,\"cmd\":\"time\",\"minute\":750}";
  msg::Command c = msg::parseCommand(c1, strlen(c1));
  check("消息：对时命令", c.cmd == msg::Cmd::TIME && c.minute == 750);
  const char* c2 = "{\"v\":1,\"cmd\":\"reset\"}";
  check("消息：远程复位不支持（S14 要人在箱子旁边）", msg::parseCommand(c2, strlen(c2)).cmd == msg::Cmd::UNKNOWN);
  const char* c3 = "{\"v\":1,\"cmd\":\"time\",\"minute\":2000}";
  check("消息：时间超出 0–1439 → 不收", msg::parseCommand(c3, strlen(c3)).cmd == msg::Cmd::UNKNOWN);

  char b[768];
  Readings rd; rd.air_in_ok = false; rd.water_ok = true; rd.water_c = 21.25f;
  Outputs o; msg::Status st; st.state = "运行";
  size_t n = msg::buildTelemetry(b, sizeof b, rd, o, st);
  float f;
  check("消息：遥测里读不到的不发、读得到的发", n > 0 && !json::getNumber(b, n, "air_c", f) && json::getNumber(b, n, "water_c", f) && f == 21.25f);
  check("消息：遥测带版本号 v=1", json::getNumber(b, n, "v", f) && f == 1);
  char t[48];
  check("消息：话题 aiplant/box1/telemetry", msg::topic(t, sizeof t, "box1", "telemetry") && !strcmp(t, "aiplant/box1/telemetry"));
}
