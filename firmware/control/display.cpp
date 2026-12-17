// ST7789 命令出处：Sitronix ST7789V 数据手册第 9 章命令表（SWRESET 01、SLPOUT 11、COLMOD 3A、MADCTL 36、
// INVON 21、NORON 13、DISPON 29、CASET 2A、RASET 2B、RAMWR 2C）。AI 摘要，待对手册核对。
// 屏幕模块：library/modules/display/gmt024-st7789.yaml（RES 脚没接 GPIO，用软件复位）。

#include "display.h"
#include <Arduino.h>
#include <SPI.h>
#include "pins.h"

namespace disp {

static SPIClass spi(FSPI);
static const SPISettings SET(40000000, MSBFIRST, SPI_MODE0);   // 临时：40MHz，线长了花屏就降到 20MHz
constexpr bool BL_ACTIVE_HIGH = true;     // 待查：gmt024-st7789.yaml“背光高有效还是低有效待到货测”
constexpr bool INVERT_COLORS = true;      // 待查：很多 ST7789 屏要开反色（INVON）颜色才对，到货看
constexpr int BL_CH = 4;                  // LEDC 通道 4（0–3 给了 PTC、灯、两个风扇）
constexpr uint32_t BL_HZ = 5000;          // 临时

static void cmd(uint8_t c) { digitalWrite(pin::DISP_DC, LOW); spi.transfer(c); digitalWrite(pin::DISP_DC, HIGH); }
static void data(uint8_t d) { spi.transfer(d); }

static void begin_tx() { spi.beginTransaction(SET); digitalWrite(pin::DISP_CS, LOW); }
static void end_tx() { digitalWrite(pin::DISP_CS, HIGH); spi.endTransaction(); }

static void window(int x, int y, int w, int h) {
  cmd(0x2A); data(x >> 8); data(x & 0xFF); data((x + w - 1) >> 8); data((x + w - 1) & 0xFF);
  cmd(0x2B); data(y >> 8); data(y & 0xFF); data((y + h - 1) >> 8); data((y + h - 1) & 0xFF);
  cmd(0x2C);
}

void begin() {
  pinMode(pin::DISP_CS, OUTPUT); digitalWrite(pin::DISP_CS, HIGH);
  pinMode(pin::DISP_DC, OUTPUT); digitalWrite(pin::DISP_DC, HIGH);
  spi.begin(pin::DISP_SCK, -1, pin::DISP_MOSI, pin::DISP_CS);
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttachChannel(pin::DISP_BL, BL_HZ, 8, BL_CH);
#else
  ledcSetup(BL_CH, BL_HZ, 8); ledcAttachPin(pin::DISP_BL, BL_CH);
#endif
  backlight(0);
  // 开机时等一会儿没关系（只在 setup 里，主循环还没开始，所有负载已经关了）
  begin_tx(); cmd(0x01); end_tx(); delay(150);           // 软件复位
  begin_tx(); cmd(0x11); end_tx(); delay(120);           // 退出睡眠
  begin_tx();
  cmd(0x3A); data(0x55);                                  // 每个点 16 位（RGB565）
  cmd(0x36); data(0x00);                                  // 方向：竖屏，从上到下（装好后看反没反）
  cmd(INVERT_COLORS ? 0x21 : 0x20);
  cmd(0x13);                                              // 正常显示
  cmd(0x29);                                              // 开显示
  end_tx();
  fillRect(0, 0, W, H, 0);
  backlight(80);
}

void backlight(uint8_t pct) {
  uint32_t duty = (uint32_t)pct * 255 / 100;
  if (!BL_ACTIVE_HIGH) duty = 255 - duty;
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(pin::DISP_BL, duty);
#else
  ledcWrite(BL_CH, duty);
#endif
}

void fillRect(int x, int y, int w, int h, uint16_t c) {
  if (x < 0) { w += x; x = 0; }
  if (y < 0) { h += y; y = 0; }
  if (x + w > W) w = W - x;
  if (y + h > H) h = H - y;
  if (w <= 0 || h <= 0) return;
  begin_tx();
  window(x, y, w, h);
  uint8_t line[2 * W];
  for (int i = 0; i < w; i++) { line[2 * i] = c >> 8; line[2 * i + 1] = c & 0xFF; }
  for (int j = 0; j < h; j++) spi.writeBytes(line, 2 * w);
  end_tx();
}

void fillCircle(int cx, int cy, int r, uint16_t c) {
  for (int dy = -r; dy <= r; dy++) {   // 一行一行画横线
    int dx = (int)sqrtf((float)(r * r - dy * dy));
    fillRect(cx - dx, cy + dy, 2 * dx + 1, 1, c);
  }
}

void drawBitmap(int x, int y, int w, int h, const uint8_t* bits, uint16_t fg, uint16_t bg) {
  if (x < 0 || y < 0 || x + w > W || y + h > H || w > W) return;
  int stride = (w + 7) / 8;
  begin_tx();
  window(x, y, w, h);
  uint8_t line[2 * W];
  for (int j = 0; j < h; j++) {
    for (int i = 0; i < w; i++) {
      bool on = bits[j * stride + i / 8] & (0x80 >> (i % 8));
      uint16_t c = on ? fg : bg;
      line[2 * i] = c >> 8; line[2 * i + 1] = c & 0xFF;
    }
    spi.writeBytes(line, 2 * w);
  }
  end_tx();
}

}  // namespace disp
