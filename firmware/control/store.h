// 把配方存进闪存（M5，N4）：断网、断电后用最后一份收到的配方。
// 闪存每个位置能擦写的次数有限（课程第 13 课），所以最多每小时写一次。

#pragma once
#include "recipe.h"

namespace store {
// 读出上次存的配方；没有、格式不对、或检查不合格 → 返回 false，r 不变（用出厂默认）
bool loadRecipe(Recipe& r);
// 记下“要存”。真正写闪存由 tick() 决定：距上次写满 1 小时才写
void requestSave(const Recipe& r);
void tick(uint32_t now_ms);
}
