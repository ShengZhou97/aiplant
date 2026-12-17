// ST7789 屏幕驱动（M6，F22）：240×320，SPI，只写不读。
// 不用现成的图形库（TFT_eSPI / LovyanGFX 要下载），只写我们用到的：清屏、填矩形、填圆、画点阵字。

#pragma once
#include <stdint.h>

namespace disp {
constexpr int W = 240, H = 320;

// RGB565：红 5 位、绿 6 位、蓝 5 位
constexpr uint16_t rgb(uint8_t r, uint8_t g, uint8_t b) { return (uint16_t)(((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)); }

void begin();
void backlight(uint8_t pct);
void fillRect(int x, int y, int w, int h, uint16_t color);
void fillCircle(int cx, int cy, int r, uint16_t color);
// 1 位点阵：bits 按行存，每行 (w+7)/8 字节，高位在左
void drawBitmap(int x, int y, int w, int h, const uint8_t* bits, uint16_t fg, uint16_t bg);
}
