#include "store.h"
#include <Arduino.h>
#include <Preferences.h>

namespace store {

static constexpr uint32_t SAVE_MIN_INTERVAL_MS = 3600UL * 1000;   // 出处：N4“闪存每小时最多写一次”
static constexpr uint32_t LAYOUT = 1;   // 存储格式版本：Recipe 结构改了就 +1，旧数据作废（不会被读错）

static Recipe pending;
static bool hasPending = false, everSaved = false;
static uint32_t lastSave = 0;

bool loadRecipe(Recipe& r) {
  Preferences p;
  if (!p.begin("aiplant", true)) return false;   // true = 只读
  bool ok = false;
  if (p.getUInt("layout", 0) == LAYOUT && p.getBytesLength("recipe") == sizeof(Recipe)) {
    Recipe t;
    p.getBytes("recipe", &t, sizeof t);
    if (validateRecipe(t)[0] == 0) { r = t; ok = true; }   // 读出来也要检查：闪存坏了也不会用怪数
  }
  p.end();
  return ok;
}

void requestSave(const Recipe& r) { pending = r; hasPending = true; }

void tick(uint32_t now) {
  if (!hasPending) return;
  if (everSaved && now - lastSave < SAVE_MIN_INTERVAL_MS) return;
  Preferences p;
  if (!p.begin("aiplant", false)) return;
  p.putUInt("layout", LAYOUT);
  p.putBytes("recipe", &pending, sizeof pending);
  p.end();
  hasPending = false; everSaved = true; lastSave = now;
  Serial.printf("配方已存进闪存（版本 %u）\n", (unsigned)pending.version);
}

}  // namespace store
