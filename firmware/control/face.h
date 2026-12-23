// 番茄车的脸（F24）：横屏 320×240，只画一双眼睛（按键是鼻子，格栅是嘴）。原创造型。
// 画法：每一帧列出一串形状（椭圆、花瓣、眼皮……），和上一帧比一比哪些形状动了，
// 只重算、重发它们盖住的那一块，所以不闪、也快。

#pragma once
#include <stdint.h>
#include "mood.h"

namespace face {
constexpr int W = 320, H = 200;                 // 脸占屏幕上面 200 行，下面 40 行留给一句话
constexpr uint16_t BG = 0x10C4;                 // 挡风玻璃的底色 rgb(16, 24, 32)
void build(Mood m, uint32_t t);                 // 列出 t 毫秒这一刻的形状
void row(int y, uint16_t* out, int xa = 0, int xb = W - 1);   // 算第 y 行，从第 xa 点到第 xb 点
// 画到屏幕。每次最多画 budget_us 微秒就先回去（不耽误控温和安全检查），下次接着画。一帧画完返回 true
bool draw(Mood m, uint32_t t, uint32_t budget_us);
void invalidate();                              // 屏幕被别的页面盖过，下次全部重画
}  // namespace face
