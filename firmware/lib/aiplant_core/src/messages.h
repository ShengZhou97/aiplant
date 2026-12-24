// 两块板和电脑之间的消息（M5）。格式说明见 firmware/MESSAGES.md（C3）。
// 纯逻辑：只管“数据 ↔ JSON 文字”，不碰网络，所以能测试。

#pragma once
#include <stdint.h>
#include <stddef.h>
#include "readings.h"
#include "recipe.h"
#include "safety.h"

namespace msg {

constexpr int VERSION = 1;   // 格式版本号（C3）。改格式时 +1，电脑据此知道怎么读

// 话题：aiplant/<设备 ID>/<后缀>。返回长度
size_t topic(char* out, size_t cap, const char* device_id, const char* suffix);

struct Status {   // 遥测里除了读数之外的东西
  uint32_t faults = 0, latched = 0;
  const char* state = "";
  uint16_t minute = 0; uint8_t clock_mode = 0;
  uint32_t recipe_version = 0;
  float rh_limit = 0, topup_ml_today = 0;
  uint32_t touches_today = 0;
  uint32_t uptime_s = 0;
};
size_t buildTelemetry(char* out, size_t cap, const Readings& r, const Outputs& o, const Status& s);
size_t buildEvent(char* out, size_t cap, const char* name, uint32_t uptime_s);

// 电脑发来的配方：只改 JSON 里出现的那几项，改完整体再检查一遍；不合格就不改，err 写原因
bool applyRecipe(const char* json, size_t n, Recipe& current, const char*& err);

enum class Cmd : uint8_t { NONE, TOPUP, DRAIN_CONFIRM, TIME, FLOWERING, MUTE, TALK_START, TALK_STOP, PHOTO, UNKNOWN };
struct Command { Cmd cmd = Cmd::NONE; int minute = -1; bool flag = false; };
// {"v":1,"cmd":"time","minute":750} 之类。版本不对、格式不对 → UNKNOWN
Command parseCommand(const char* json, size_t n);
const char* cmdName(Cmd c);

struct Outdoor { bool ok = false, pm_ok = false, t_ok = false; float pm25 = 0, t_c = 0; };
bool parseOutdoor(const char* json, size_t n, Outdoor& out);

// 日程（F23）：电脑发 {"v":1,"s1":"14:00 授粉","s2":"…"}，最多 4 条，保留消息。文字直接用 UTF-8，不用 \u 转义
struct Schedule { uint8_t n = 0; char item[4][48] = {}; };
bool parseSchedule(const char* json, size_t n, Schedule& out);

// 电脑说的一句话（F25、验收 C3）：TVOC 升高、里程碑、“今天有 2 朵花等你”。
// {"v":1,"text":"…","ttl_s":3600,"celebrate":true}：显示 ttl_s 秒（默认 1 小时）；celebrate = 表情庆祝（里程碑）
struct Note { char text[64] = {}; uint32_t ttl_s = 3600; bool celebrate = false; };
bool parseNote(const char* json, size_t n, Note& out);

}  // namespace msg
