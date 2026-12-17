#include "ui.h"
#include <Arduino.h>
#include <math.h>
#include <string.h>
#include "display.h"
#include "font_data.h"
#include "safety.h"

namespace ui {

using disp::rgb;
static const uint16_t BG = rgb(16, 24, 20), FG = rgb(235, 240, 230), DIM = rgb(130, 150, 135),
                      LEAF = rgb(120, 200, 110), WARN = rgb(240, 170, 60), BAD = rgb(230, 80, 70), INK = rgb(20, 40, 25);

static int page = 0;
constexpr int PAGES = 4;   // 主页、日程、读数、故障
void nextPage() { page = (page + 1) % PAGES; }

// ---------- 文字：UTF-8 → 码位 → 点阵 ----------
static const font::Glyph* findGlyph(uint32_t cp) {
  int lo = 0, hi = font::COUNT - 1;            // 码位排好序了，二分查找（课程第 35 课）
  while (lo <= hi) {
    int mid = (lo + hi) / 2;
    if (font::glyphs[mid].cp == cp) return &font::glyphs[mid];
    if (font::glyphs[mid].cp < cp) lo = mid + 1; else hi = mid - 1;
  }
  return nullptr;
}
static uint32_t nextCp(const char*& p) {
  uint8_t c = *p++;
  if (c < 0x80) return c;
  int n = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : 1;
  uint32_t cp = c & (0x3F >> n);
  while (n-- && *p) cp = (cp << 6) | (*p++ & 0x3F);
  return cp;
}

// 数码管数字（不需要字体）：7 段，用矩形画
static void segDigit(int x, int y, int w, int h, int t, char ch, uint16_t fg, uint16_t bg) {
  static const uint8_t SEG[10] = {0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F};   // gfedcba
  disp::fillRect(x, y, w, h, bg);
  if (ch == ':') { disp::fillRect(x + w / 2 - t / 2, y + h / 3, t, t, fg); disp::fillRect(x + w / 2 - t / 2, y + 2 * h / 3 - t, t, t, fg); return; }
  if (ch == '.') { disp::fillRect(x + w / 2 - t / 2, y + h - t, t, t, fg); return; }
  if (ch == '-') { disp::fillRect(x, y + h / 2 - t / 2, w, t, fg); return; }
  if (ch < '0' || ch > '9') return;
  uint8_t s = SEG[ch - '0'];
  int hh = h / 2;
  if (s & 0x01) disp::fillRect(x, y, w, t, fg);                     // a
  if (s & 0x02) disp::fillRect(x + w - t, y, t, hh, fg);            // b
  if (s & 0x04) disp::fillRect(x + w - t, y + hh, t, h - hh, fg);   // c
  if (s & 0x08) disp::fillRect(x, y + h - t, w, t, fg);             // d
  if (s & 0x10) disp::fillRect(x, y + hh, t, h - hh, fg);           // e
  if (s & 0x20) disp::fillRect(x, y, t, hh, fg);                    // f
  if (s & 0x40) disp::fillRect(x, y + hh - t / 2, w, t, fg);        // g
}

// 画一行字，返回画到的 x。字体里没有的字：数字用小数码管，其他画个小方框
static int text(int x, int y, const char* s, uint16_t fg, uint16_t bg) {
  const char* p = s;
  while (*p) {
    uint32_t cp = nextCp(p);
    const font::Glyph* g = findGlyph(cp);
    if (g) { disp::drawBitmap(x, y, g->w, font::H, font::bits + g->off, fg, bg); x += g->w; }
    else if ((cp >= '0' && cp <= '9') || cp == '.' || cp == ':' || cp == '-') { segDigit(x + 1, y + 1, 6, font::H - 2, 2, (char)cp, fg, bg); x += 8; }
    else if (cp == ' ') x += 4;
    else { disp::fillRect(x + 1, y + 2, font::H - 2, font::H - 4, DIM); x += font::H; }
    if (x > disp::W - 8) break;
  }
  return x;
}

// 这一行有多宽（像素），用来居中、判断放不放得下
static int textWidth(const char* s) {
  int w = 0;
  for (const char* p = s; *p;) {
    uint32_t cp = nextCp(p);
    const font::Glyph* g = findGlyph(cp);
    w += g ? g->w : (cp == ' ' ? 4 : (cp < 0x80 ? 8 : font::H));
  }
  return w;
}

// 放大 2 倍画一行（主页那句话）：每个点变成 2×2，像素风。先在小缓冲区里放大，再一次发给屏幕
static void text2x(int x, int y, const char* s, uint16_t fg, uint16_t bg) {
  static uint8_t big[((2 * 16 + 7) / 8) * 2 * font::H];   // 最宽 16 点的字放大后的缓冲区
  for (const char* p = s; *p;) {
    uint32_t cp = nextCp(p);
    const font::Glyph* g = findGlyph(cp);
    if (!g || g->w > 16) { x += 2 * font::H; continue; }
    int sw = (g->w + 7) / 8, bw = (2 * g->w + 7) / 8;
    memset(big, 0, bw * 2 * font::H);
    for (int j = 0; j < font::H; j++)
      for (int i = 0; i < g->w; i++)
        if (font::bits[g->off + j * sw + i / 8] & (0x80 >> (i % 8)))
          for (int dy = 0; dy < 2; dy++)
            for (int dx = 0; dx < 2; dx++) {
              int X = 2 * i + dx, Y = 2 * j + dy;
              big[Y * bw + X / 8] |= 0x80 >> (X % 8);
            }
    disp::drawBitmap(x, y, 2 * g->w, 2 * font::H, big, fg, bg);
    x += 2 * g->w;
  }
}

// 主页那句话：放得下就放大 2 倍、居中；放不下就用原大小（课程第 35 课）
// 从 s 开始，宽度不超过 maxw 的那一段在哪里结束（不切开一个字）
static const char* fitEnd(const char* s, int maxw) {
  int w = 0;
  const char* p = s;
  while (*p) {
    const char* q = p;
    uint32_t cp = nextCp(q);
    const font::Glyph* g = findGlyph(cp);
    int cw = g ? g->w : (cp == ' ' ? 4 : (cp < 0x80 ? 8 : font::H));
    if (w + cw > maxw) break;
    w += cw; p = q;
  }
  return p;
}

// 画 s 的前 n 个字节（一行）
static void textN(int x, int y, const char* s, const char* end, uint16_t fg) {
  char buf[96];
  size_t n = (size_t)(end - s) < sizeof buf - 1 ? (size_t)(end - s) : sizeof buf - 1;
  memcpy(buf, s, n); buf[n] = 0;
  text(x, y, buf, fg, BG);
}

// 主页那句话：放得下就放大 2 倍、居中；放不下就用原大小，最多两行（课程第 35 课）
static void headline(int y, const char* s, uint16_t fg) {
  disp::fillRect(0, y, disp::W, 2 * font::H + 2, BG);
  int w = textWidth(s);
  if (font::COUNT > 0 && 2 * w <= disp::W - 8) { text2x((disp::W - 2 * w) / 2, y, s, fg, BG); return; }
  const char* e1 = fitEnd(s, disp::W - 16);
  if (!*e1) { text((disp::W - w) / 2, y + font::H / 2, s, fg, BG); return; }
  textN(8, y, s, e1, fg);
  const char* e2 = fitEnd(e1, disp::W - 16);
  textN(8, y + font::H + 2, e1, e2, fg);
}

// ---------- 表情（F24）----------
static void face(Mood m) {
  const int cx = 120, cy = 144, r = 62;   // 上下留给时间（到 76）和那句话（从 210）
  uint16_t skin = m == Mood::WORRIED ? WARN : m == Mood::THIRSTY ? rgb(200, 190, 90) : LEAF;
  disp::fillRect(cx - r - 4, cy - r - 4, 2 * r + 8, 2 * r + 8, BG);
  disp::fillCircle(cx, cy, r, skin);
  // 眼睛
  if (m == Mood::SLEEP) { disp::fillRect(cx - 32, cy - 14, 20, 4, INK); disp::fillRect(cx + 12, cy - 14, 20, 4, INK); }
  else if (m == Mood::ITCHY || m == Mood::CELEBRATE) {   // 眯眼：^ ^
    for (int i = 0; i < 8; i++) { disp::fillRect(cx - 30 + i, cy - 12 - i, 3, 3, INK); disp::fillRect(cx - 16 + i, cy - 20 + i, 3, 3, INK);
                                  disp::fillRect(cx + 14 + i, cy - 12 - i, 3, 3, INK); disp::fillRect(cx + 28 + i, cy - 20 + i, 3, 3, INK); }
  } else { disp::fillCircle(cx - 22, cy - 14, 7, INK); disp::fillCircle(cx + 22, cy - 14, 7, INK); }
  // 嘴：用一串小圆点画抛物线。笑 = 往下弯，难受 = 往上弯
  float bend = 0;
  switch (m) {
    case Mood::HAPPY: case Mood::CELEBRATE: bend = 14; break;
    case Mood::ITCHY: bend = 18; break;
    case Mood::COLD: case Mood::HOT: case Mood::THIRSTY: bend = -10; break;
    case Mood::WORRIED: bend = -6; break;
    default: bend = 0;
  }
  if (m == Mood::THANKS) { disp::fillCircle(cx, cy + 26, 10, INK); disp::fillCircle(cx, cy + 26, 5, skin); }   // 嘟嘴吹气“O”
  else if (m == Mood::SLEEP) disp::fillRect(cx - 10, cy + 24, 20, 4, INK);
  else for (int i = -24; i <= 24; i += 2) {
    float u = i / 24.0f;
    disp::fillCircle(cx + i, cy + 22 + (int)(bend * (1 - u * u)) - (bend < 0 ? (int)bend : 0), 2, INK);
  }
  if (m == Mood::COLD) { disp::fillRect(cx - r - 2, cy - 4, 6, 8, rgb(120, 180, 255)); disp::fillRect(cx + r - 4, cy - 4, 6, 8, rgb(120, 180, 255)); }
}

// ---------- 重画控制：每块区域记一个“指纹”，变了才重画 ----------
static uint32_t hashStr(uint32_t h, const char* s) { while (*s) h = h * 31 + (uint8_t)*s++; return h; }
static uint32_t lastHash[8];
static bool changed(int region, uint32_t h) { if (lastHash[region] == h) return false; lastHash[region] = h; return true; }

void begin() {
  disp::begin();
  disp::fillRect(0, 0, disp::W, disp::H, BG);
  for (auto& h : lastHash) h = 0xFFFFFFFF;
}

static void fmt1(char* b, size_t n, bool ok, float v, const char* unit) { if (ok) snprintf(b, n, "%.1f%s", v, unit); else snprintf(b, n, "--%s", unit); }

static void pageMain(const State& s) {
  const Readings& r = *s.r;
  // 时间（F23）：大号数码管
  char t[8]; snprintf(t, sizeof t, "%02d:%02d", s.minute / 60, s.minute % 60);
  if (changed(1, hashStr(s.clock_mode, t))) {
    int x = 40;
    for (const char* p = t; *p; p++) { segDigit(x, 12, *p == ':' ? 12 : 28, 46, 6, *p, s.clock_mode == 2 ? FG : DIM, BG); x += (*p == ':' ? 16 : 34); }
  }
  // 时间下面那一行：对上时 = 日期和星期（F23）；没对上 = 告诉你时间不可靠
  const char* sub = s.clock_mode == 0 ? "时间未知" : s.clock_mode == 1 ? "估计时间" : s.date;
  if (changed(0, hashStr(11, sub))) {
    disp::fillRect(0, 60, disp::W, font::H, BG);
    text((disp::W - textWidth(sub)) / 2, 60, sub, DIM, BG);
  }
  if (changed(2, (uint32_t)s.mood + 1)) face(s.mood);
  // 一句话：main 里按要紧程度选好了（chooseHeadline）
  if (changed(3, hashStr(7 + s.headline_warn, s.headline))) headline(210, s.headline, s.headline_warn ? WARN : FG);
  // 你和植物的温湿度（F23）
  char a[16], b[16], w[16], room[16], rr[16];
  fmt1(a, sizeof a, r.air_in_ok, r.air_in_c, ""); fmt1(b, sizeof b, r.air_in_ok, r.rh_in, "%");
  fmt1(w, sizeof w, r.water_ok, r.water_c, ""); fmt1(room, sizeof room, r.air_out_ok, r.air_out_c, ""); fmt1(rr, sizeof rr, r.air_out_ok, r.rh_out, "%");
  char l1[96], l2[64];
  snprintf(l1, sizeof l1, "植物 %s° %s  水 %s°", a, b, w);
  snprintf(l2, sizeof l2, "你那边 %s° %s", room, rr);
  if (changed(4, hashStr(hashStr(1, l1), l2))) {
    disp::fillRect(0, 248, disp::W, 2 * (font::H + 4), BG);
    text(12, 248, l1, FG, BG); text(12, 248 + font::H + 4, l2, DIM, BG);
  }
  // 状态条：故障 / 网络
  char st[48];
  if (s.faults & 0xFFFF) snprintf(st, sizeof st, "%s%s", s.latched ? "故障：按住静音3秒复位" : "注意", s.muted ? " 已静音" : "");
  else if (s.net_enabled && !s.mqtt) snprintf(st, sizeof st, "电脑离线");
  else if (s.net_enabled && !s.bird) snprintf(st, sizeof st, "小鸟离线");
  else st[0] = 0;
  if (changed(5, hashStr(3, st))) { disp::fillRect(0, 296, disp::W, font::H + 6, BG); text(12, 298, st, (s.faults & 0xFFFF) ? BAD : DIM, BG); }
}

static void pageDetail(const State& s) {
  const Readings& r = *s.r;
  char l[8][48];
  snprintf(l[0], 48, "目标 %.1f°  湿度上限 %.0f%%", s.air_target, s.rh_limit);
  if (r.co2_ok) snprintf(l[1], 48, "CO2 %.0f ppm", r.co2_ppm); else snprintf(l[1], 48, "CO2 预热中");
  // F26：TVOC 一律标“仅供参考”。指数由电脑算，这里只显示原始值有没有
  snprintf(l[2], 48, "TVOC %s（仅供参考）", r.voc_ok ? "有读数" : "--");
  snprintf(l[3], 48, "循环风扇 %d rpm  排气 %s", r.fan_circ_rpm, r.fan_exh_spinning ? "转" : "停");
  snprintf(l[4], 48, "水位 %s  漏水 %s", r.water_low ? "低" : "正常", r.leak ? "有" : "无");
  snprintf(l[5], 48, "方向开关 %s", r.dir_refill ? "补水" : "排水");
  snprintf(l[6], 48, "触摸 %u", (unsigned)r.touch_raw);
  snprintf(l[7], 48, "Wi-Fi %s  电脑 %s  小鸟 %s", s.wifi ? "通" : "断", s.mqtt ? "通" : "断", s.bird ? "在" : "不在");
  uint32_t h = 9;
  for (auto& x : l) h = hashStr(h, x);
  if (!changed(6, h)) return;
  for (int i = 0; i < 8; i++) { disp::fillRect(0, 20 + i * 30, disp::W, font::H + 4, BG); text(10, 22 + i * 30, l[i], FG, BG); }
}

static void pageFaults(const State& s) {
  if (!changed(7, s.faults * 7 + s.latched)) return;
  disp::fillRect(0, 0, disp::W, disp::H, BG);
  text(10, 10, "故障和提示", FG, BG);
  int y = 40;
  if (!s.faults) text(10, y, "一切正常", LEAF, BG);
  for (int b = 0; b < 32; b++) if (s.faults & (1u << b)) {
    char l[64]; snprintf(l, sizeof l, "%s%s", SafetyLayer::name(1u << b), (s.latched & (1u << b)) ? "（要复位）" : "");
    text(10, y, l, b < 16 ? BAD : WARN, BG); y += font::H + 10;
  }
}

// 日程页（F23）：电脑发来的，最多 4 条
static void pageSchedule(const State& s) {
  uint32_t h = 13;
  if (s.schedule) for (int i = 0; i < s.schedule->n; i++) h = hashStr(h, s.schedule->item[i]);
  h = hashStr(h, s.date);
  if (!changed(0, h)) return;
  disp::fillRect(0, 0, disp::W, disp::H, BG);
  text(10, 10, "今天的日程", FG, BG);
  text(10 + textWidth("今天的日程") + 8, 10, s.date, DIM, BG);
  if (!s.schedule || s.schedule->n == 0) { text(10, 50, s.mqtt ? "今天没有安排" : "电脑没连上，看不到日程", DIM, BG); return; }
  for (int i = 0; i < s.schedule->n; i++) {
    const char* p = s.schedule->item[i];
    int y = 50 + i * 2 * (font::H + 6);
    const char* e = fitEnd(p, disp::W - 20);
    textN(10, y, p, e, FG);
    if (*e) textN(18, y + font::H + 2, e, fitEnd(e, disp::W - 28), FG);   // 太长就折到第二行
  }
}

void update(const State& s, uint32_t now) {
  static uint32_t last = 0;
  static int lastPage = -1;
  if (now - last < 500 || !s.r) return;
  last = now;
  if (page != lastPage) { disp::fillRect(0, 0, disp::W, disp::H, BG); for (auto& h : lastHash) h = 0xFFFFFFFF; lastPage = page; }
  if (page == 0) pageMain(s);
  else if (page == 1) pageSchedule(s);
  else if (page == 2) pageDetail(s);
  else pageFaults(s);
}

}  // namespace ui
