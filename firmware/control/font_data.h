// 占位：还没有字体（待人定用哪个开源点阵字体，见 tools/make_font.py）。
// 没有字的时候，屏幕上的文字画成小方框；数字用“数码管”画法，不受影响。
#pragma once
#include <stdint.h>
namespace font {
constexpr int H = 12;
struct Glyph { uint32_t cp; uint8_t w; uint32_t off; };
constexpr int COUNT = 0;
static const Glyph glyphs[] = {{0, 0, 0}};
static const uint8_t bits[] = {0};
}  // namespace font
