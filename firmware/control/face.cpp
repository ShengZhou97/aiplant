#pragma GCC optimize("O2")   // 每帧要算几万个点，让编译器优化速度
#include "face.h"
#include <Arduino.h>
#include <math.h>
#include <string.h>
#include "display.h"

namespace face {

using disp::rgb;
enum Kind : uint8_t { ELL, GLOW, STAR, LID, HEART, PETAL };
// c → c2：从上到下渐变，p 是从哪里开始变。GLOW 的 p 是浓度，LID 的 p 是斜度，PETAL 的 (p, q) 是花瓣方向
// clip：只画在第几个形状里面（瞳孔、眼皮不会跑到眼睛外面），-1 = 不限制
struct Shape { Kind k; int8_t clip; float x, y, rx, ry, p, q; uint16_t c, c2; };
constexpr int MAXS = 48;
static Shape S[MAXS];
static int n = 0;
static int add(Kind k, float x, float y, float rx, float ry, uint16_t c, uint16_t c2, float p = 0, float q = 0, int clip = -1) {
  if (n >= MAXS || rx < 0.5f || ry < 0.5f) return -1;
  S[n] = {k, (int8_t)clip, x, y, rx, ry, p, q, c, c2};
  return n++;
}
static void ell(float x, float y, float rx, float ry, uint16_t c) { add(ELL, x, y, rx, ry, c, c); }
static void glow(float x, float y, float rx, float ry, uint16_t c, float a) { add(GLOW, x, y, rx, ry, c, c, a); }
static void star(float x, float y, float r, uint16_t c) { add(STAR, x, y, r, r, c, c); }

static const uint16_t LIDC = rgb(214, 66, 48), LIDLINE = rgb(110, 28, 26);   // 眼皮：番茄红，和车身一个颜色
static const uint16_t CREAM = rgb(255, 248, 232), SHADE = rgb(240, 214, 190), INK = rgb(44, 22, 26), LEAF = rgb(96, 176, 84),
                      WHITE = rgb(255, 255, 255), BLUSH = rgb(255, 96, 88), ICE = rgb(120, 200, 255), DROP = rgb(90, 180, 250),
                      GOLD = rgb(255, 208, 64), ORANGE = rgb(240, 130, 40), TOMATO = rgb(236, 72, 52), AMBER = rgb(255, 176, 60);

// ---------- 小工具 ----------
static float clamp01(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
static float ease(float v) { v = clamp01(v); return v * v * (3 - 2 * v); }
static float rnd(uint32_t k) { k = (k ^ 61) ^ (k >> 16); k *= 9; k ^= k >> 4; k *= 0x27d4eb2d; k ^= k >> 15; return (k & 0xFFFF) / 65535.0f; }   // 同样的 k 总是同一个数
static float wave(uint32_t t, uint32_t period) { return sinf((t % period) * 6.2831853f / period); }

// 眨眼：每 3.6 秒里挑一个时刻，闭上再睁开共 0.26 秒。返回睁开多少（1 = 全开）
static float blink(uint32_t t) {
  uint32_t slot = t / 3600, at = 400 + (uint32_t)(rnd(slot) * 2600), d = t % 3600 - at;
  if (d >= 260) return 1;
  return d < 100 ? 1 - ease(d / 100.0f) : ease((d - 100) / 160.0f);
}
// 眼神：每 2.4 秒换个方向看，0.25 秒转过去；一半时候看正前方
static void gaze(uint32_t t, float& gx, float& gy) {
  auto at = [](uint32_t s, float& x, float& y) { x = y = 0; if (rnd(s + 77) > 0.5f) { x = (rnd(s * 3 + 1) - 0.5f) * 22; y = (rnd(s * 3 + 2) - 0.5f) * 12; } };
  uint32_t s = t / 2400; float x0, y0, x1, y1;
  at(s ? s - 1 : 0, x0, y0); at(s, x1, y1);
  float u = ease((t % 2400) / 250.0f);
  gx = x0 + (x1 - x0) * u; gy = y0 + (y1 - y0) * u;
}

// ---------- 眼睛 ----------
constexpr float LX = 96, RX = 224, EY = 96, ERX = 52, ERY = 64;

// 眼睛。open 睁开多少；size 瞳孔大小；(gx, gy) 往哪看；lid 眼皮平时盖住多少（0–1）；tilt 眼皮斜度（正 = 往右边低）
static void eye(float x, float y, float open, float size, float gx, float gy, float lid = 0, float tilt = 0) {
  int e = add(ELL, x, y, ERX, ERY, CREAM, SHADE, 0.3f);
  float ix = 38 * size, iy = 48 * size, cx = x + gx, cy = y + gy;
  add(ELL, cx, cy, ix, iy, INK, LEAF, 0.45f, 0, e);                  // 瞳孔：上面深，下面透出叶子绿
  add(ELL, cx + ix * 0.32f, cy - iy * 0.40f, ix * 0.34f, iy * 0.30f, WHITE, WHITE, 0, 0, e);
  add(ELL, cx - ix * 0.38f, cy + iy * 0.34f, ix * 0.15f, iy * 0.13f, WHITE, WHITE, 0, 0, e);
  float shut = 1 - open * (1 - lid);                                  // 眨眼 = 眼皮从上面盖下来
  if (shut < 0.02f) return;
  float ly = y - ERY - 4 + shut * (2 * ERY + 4);
  add(LID, x, ly + 5, ERX + 1, 2 * ERY + 9, LIDLINE, LIDLINE, tilt * open, 0, e);
  add(LID, x, ly, ERX + 1, 2 * ERY + 9, LIDC, LIDC, tilt * open, 0, e);
}
// 弯弯的闭眼：一个椭圆挖掉错开一点的另一个，两头自然变尖。up：笑眯眯；不 up：睡着
static void arc(float x, float y, bool up, uint16_t c) {
  float d = up ? 14 : -12;
  ell(x, y, 46, 38, c); ell(x, y + d, 47, 38, BG);
}
static void cheeks(uint16_t c, float a, float dx = 0) { glow(42 + dx, 166, 38, 24, c, a); glow(278 + dx, 166, 38, 24, c, a); }
static void drop(float x, float y, float r) {            // 水滴：上尖下圆
  for (int i = 0; i < 7; i++) { float u = i / 6.0f; ell(x, y - r * 1.9f * (1 - u), r * (0.12f + 0.88f * u * u), r * (0.35f + 0.65f * u), DROP); }
  ell(x - r * 0.35f, y - r * 0.05f, r * 0.2f, r * 0.32f, WHITE);
}
static void heart(float x, float y, float r, uint16_t c) { add(HEART, x, y, r * 1.2f, r * 1.25f, c, c, r); }
static void flower(float x, float y, float r, float a) {  // 番茄花：五片尖花瓣，中间一簇橙色花药
  for (int i = 0; i < 5; i++) { float b = a + i * 1.2566371f, s = sinf(b), k = cosf(b); add(PETAL, x + s * r * 0.55f, y - k * r * 0.55f, r * 0.5f, r * 0.5f, GOLD, GOLD, s, -k); }
  ell(x, y, r * 0.27f, r * 0.27f, ORANGE); ell(x - r * 0.07f, y - r * 0.08f, r * 0.12f, r * 0.12f, AMBER);
}

// ---------- 九种表情 ----------
void build(Mood m, uint32_t t) {
  n = 0;
  float gx, gy, o = blink(t); gaze(t, gx, gy);
  switch (m) {
    case Mood::HAPPY: {
      eye(LX, EY, o, 1, gx, gy); eye(RX, EY, o, 1, gx, gy);
      ell(LX, EY + 100, 74, 48, BG); ell(RX, EY + 100, 74, 48, BG);   // 脸颊把眼睛下边托起来 = 笑眼
      cheeks(BLUSH, 0.8f); break;
    }
    case Mood::ITCHY: {                                   // 好痒：眯眼笑，左右抖
      float d = 7 * wave(t, 260);
      arc(LX + d, EY + 6, true, CREAM); arc(RX + d, EY + 6, true, CREAM); cheeks(BLUSH, 1, d); break;
    }
    case Mood::THANKS: {                                  // 谢谢你的气：爱心眼，一跳一跳
      float r = 46 + 4 * wave(t, 900);
      heart(LX, EY - 4, r, TOMATO); heart(RX, EY - 4, r, TOMATO);
      ell(LX - 24, EY - 26, 10, 8, WHITE); ell(RX - 24, EY - 26, 10, 8, WHITE); cheeks(BLUSH, 0.9f); break;
    }
    case Mood::THIRSTY: {                                 // 我渴了：眼皮往下耷拉，盯着一滴水
      eye(LX, EY, o, 0.8f, 10, 16, 0.30f, -0.35f); eye(RX, EY, o, 0.8f, -10, 16, 0.30f, 0.35f);
      drop(160, 166 + 4 * wave(t, 1600), 14); break;
    }
    case Mood::COLD: {                                    // 有点冷：半睁眼，发抖，脸发青，飘雪花
      float d = (t / 60) % 2 ? 1.5f : -1.5f;
      eye(LX + d, EY, o, 0.72f, 0, 6, 0.26f, -0.15f); eye(RX + d, EY, o, 0.72f, 0, 6, 0.26f, 0.15f);
      cheeks(ICE, 0.7f, d);
      for (int i = 0; i < 6; i++) { float y = (float)((t / 14 + i * 71) % 230) - 15; star((i * 58 + 14) + 8 * wave(t + i * 700, 3000), y, 7 + i % 3 * 3, ICE); }
      break;
    }
    case Mood::HOT: {                                     // 有点热：眼皮沉，脸通红，汗滴往下滑
      eye(LX, EY, o, 0.9f, gx * 0.4f, 12, 0.46f, -0.08f); eye(RX, EY, o, 0.9f, gx * 0.4f, 12, 0.46f, 0.08f);
      cheeks(TOMATO, 1); float u = (t % 2600) / 2600.0f; drop(297, 40 + 90 * u * u, 13); break;
    }
    case Mood::CELEBRATE: {                               // 开花啦：眼睛开成番茄花，慢慢转，撒星星
      static const uint16_t C[4] = {TOMATO, LEAF, GOLD, ICE};
      for (int i = 0; i < 9; i++) { float s = wave(t + i * 430, 1700); star(18 + rnd(i * 5 + 3) * 284, 12 + rnd(i * 5 + 4) * 176, 5 + 6 * (s > 0 ? s : 0), C[i % 4]); }
      float a = 0.35f * wave(t, 2400), r = 58 + 3 * wave(t, 800);
      flower(LX, EY, r, a); flower(RX, EY, r, -a); cheeks(BLUSH, 0.9f);
      break;
    }
    case Mood::SLEEP: {                                   // 我睡啦：闭眼，月亮，星星，呼吸
      float b = 2.5f * wave(t, 4200);
      arc(LX, EY + 16 + b, false, SHADE); arc(RX, EY + 16 + b, false, SHADE); cheeks(BLUSH, 0.4f);
      ell(268, 38, 24, 24, GOLD); ell(258, 32, 21, 21, BG);
      star(40, 34, 7 + 2 * wave(t, 2600), CREAM); star(128, 22, 5 + 2 * wave(t + 900, 3100), CREAM); star(212, 48, 6 + 2 * wave(t + 1700, 2900), CREAM); break;
    }
    case Mood::WORRIED: {                                 // 出问题了：担心的眼神，中间一个感叹号
      eye(LX - 6, EY, o, 0.62f, gx * 0.6f, gy * 0.5f, 0.20f, -0.45f); eye(RX + 6, EY, o, 0.62f, gx * 0.6f, gy * 0.5f, 0.20f, 0.45f);
      float y = 3 * wave(t, 1000); ell(160, 62 + y, 8, 26, AMBER); ell(160, 102 + y, 8, 8, AMBER); cheeks(AMBER, 0.45f); break;
    }
  }
}

// ---------- 一行一行算颜色 ----------
static uint16_t mix(uint16_t a, uint16_t b, float k) {
  if (k <= 0) return a;
  if (k >= 1) return b;
  int q = (int)(k * 32), r = a >> 11, g = (a >> 5) & 63, l = a & 31;
  return (uint16_t)(((r + (((b >> 11) - r) * q) / 32) << 11) | ((g + ((((b >> 5) & 63) - g) * q) / 32) << 5) | (l + (((b & 31) - l) * q) / 32));
}
// 点 (x, y) 有多少在形状里面：0 = 外面，1 = 里面，边上是中间值（这样边是平滑的）
static inline float ellCov(const Shape& s, float dx, float dy) {
  float ax = 1 / (s.rx * s.rx), ay = 1 / (s.ry * s.ry), f = 1 - dx * dx * ax - dy * dy * ay;
  if (f <= -0.2f) return 0;
  if (f >= 0.5f && s.rx > 8 && s.ry > 8) return 1;
  float gx = dx * ax, gy = dy * ay;
  return clamp01(0.5f + f / (2 * sqrtf(gx * gx + gy * gy) + 1e-4f));
}
static inline float cov(const Shape& s, float dx, float dy) {
  switch (s.k) {
    case ELL: return ellCov(s, dx, dy);
    case GLOW: { float f = 1 - dx * dx / (s.rx * s.rx) - dy * dy / (s.ry * s.ry); return f <= 0 ? 0 : s.p * (f > 0.7f ? 1 : f / 0.7f); }
    case STAR: { float e = 1 - sqrtf(fabsf(dy) / s.ry); return e <= 0 ? 0 : clamp01(s.rx * e * e + 0.5f - fabsf(dx)); }
    case LID: return clamp01(s.p * dx - dy + 0.5f);                  // 斜线上面的部分
    case HEART: {                                                     // (x² + y² − 1)³ = x²·y³
      float u = dx / s.p, v = -dy / s.p, a = u * u + v * v - 1, f = a * a * a - u * u * v * v * v;
      if (f < -0.03f) return 1;
      if (f > 0.5f) return 0;
      float gu = 6 * u * a * a - 2 * u * v * v * v, gv = 6 * v * a * a - 3 * u * u * v * v;
      return clamp01(0.5f - f * s.p / (sqrtf(gu * gu + gv * gv) + 1e-3f));
    }
    case PETAL: {                                                     // 两个大圆重叠的部分 = 两头尖的花瓣
      float L = s.rx, w = L * 0.50f, R = (L * L + w * w) / (2 * w), o = R - w;
      float along = dx * s.p + dy * s.q, side = fabsf(dx * s.q - dy * s.p) + o;
      return clamp01(0.5f + (R * R - along * along - side * side) / (2 * R));
    }
  }
  return 0;
}
// 椭圆在这一行里“肯定实心”的一段。太小的椭圆没有
static bool solid(const Shape& s, float dy, int& a, int& b) {
  if (s.rx < 4 || s.ry < 4) return false;
  float v = dy / (s.ry - 1.5f), q = 1 - v * v;
  if (q <= 0) return false;
  float h = (s.rx - 1.5f) * sqrtf(q) - 0.5f;
  if (h < 1) return false;
  a = (int)ceilf(s.x - h); b = (int)floorf(s.x + h);
  return a <= b;
}
void row(int y, uint16_t* out, int xa, int xb) {
  for (int x = xa; x <= xb; x++) out[x] = BG;
  for (int i = 0; i < n; i++) {
    const Shape& s = S[i];
    float dy = y - s.y;
    if (fabsf(dy) > s.ry + 1) continue;
    float hw = s.rx + 1;                                              // 这一行最宽到哪里
    if (s.k == ELL || s.k == GLOW) { float v = dy / (s.ry + 1); hw = v * v < 1 ? (s.rx + 1) * sqrtf(1 - v * v) + 1 : 1; }
    int x0 = (int)floorf(s.x - hw), x1 = (int)ceilf(s.x + hw);
    const Shape* cl = s.clip >= 0 ? &S[s.clip] : nullptr;
    float cdy = cl ? y - cl->y : 0;
    if (cl) {
      float v = cdy / (cl->ry + 1); if (v * v >= 1) continue;
      float h = (cl->rx + 1) * sqrtf(1 - v * v) + 1;
      if (x0 < cl->x - h) x0 = (int)(cl->x - h);
      if (x1 > cl->x + h) x1 = (int)(cl->x + h);
    }
    if (x0 < xa) x0 = xa;
    if (x1 > xb) x1 = xb;
    if (x0 > x1) continue;
    uint16_t c = s.c;
    if (s.c != s.c2) c = mix(s.c, s.c2, ((dy / s.ry + 1) * 0.5f - s.p) / (1 - s.p));
    // 快速通道：中间这一段 [a, b] 肯定完全在里面，直接填色，不用一个点一个点算
    int a = 1, b = 0;
    if (s.k == ELL && solid(s, dy, a, b)) {}
    else if (s.k == LID) {
      float e0 = s.p * (x0 - s.x) - dy, e1 = s.p * (x1 - s.x) - dy;
      if (e0 < -0.5f && e1 < -0.5f) continue;                         // 整行都没盖到
      if (e0 > 0.5f && e1 > 0.5f) { a = x0; b = x1; }
    }
    if (cl && a <= b) { int ca, cb; if (solid(*cl, cdy, ca, cb)) { if (a < ca) a = ca; if (b > cb) b = cb; } else b = a - 1; }
    if (a < x0) a = x0;
    if (b > x1) b = x1;
    for (int x = x0; x <= x1; x++) {
      if (x == a && a <= b) { for (; x <= b; x++) out[x] = c; if (x > x1) break; }
      float k = cov(s, x - s.x, dy);
      if (k <= 0) continue;
      if (cl) k *= ellCov(*cl, x - cl->x, cdy);
      out[x] = k >= 1 ? c : mix(out[x], c, k);
    }
  }
}

// 哪些地方要重画：每行记一段 [from, to]。形状和上一帧不一样，就把它旧的位置和新的位置都算进去
static Shape P[MAXS];
static int np = 0;
static int16_t from[H], to[H];
static bool valid = false, busy = false;
static int next = 0;                    // 这一帧画到第几行了
void invalidate() { valid = false; busy = false; }

static bool same(const Shape& a, const Shape& b) {
  return a.k == b.k && a.clip == b.clip && a.x == b.x && a.y == b.y && a.rx == b.rx && a.ry == b.ry && a.p == b.p && a.q == b.q && a.c == b.c && a.c2 == b.c2;
}
static void mark(const Shape* list, const Shape& s) {
  float x0 = s.x - s.rx, x1 = s.x + s.rx, y0 = s.y - s.ry, y1 = s.y + s.ry;
  if (s.clip >= 0) { const Shape& c = list[s.clip]; x0 = fmaxf(x0, c.x - c.rx); x1 = fminf(x1, c.x + c.rx); y0 = fmaxf(y0, c.y - c.ry); y1 = fminf(y1, c.y + c.ry); }
  int xa = (int)floorf(x0) - 2, xb = (int)ceilf(x1) + 2, ya = (int)floorf(y0) - 2, yb = (int)ceilf(y1) + 2;
  if (xa < 0) xa = 0;
  if (xb > W - 1) xb = W - 1;
  if (ya < 0) ya = 0;
  if (yb > H - 1) yb = H - 1;
  if (xa > xb) return;
  for (int y = ya; y <= yb; y++) { if (xa < from[y]) from[y] = xa; if (xb > to[y]) to[y] = xb; }
}
bool draw(Mood m, uint32_t t, uint32_t budget_us) {
  static uint16_t buf[W];
  uint32_t t0 = micros();
  if (!busy) {                          // 一帧里的形状只在开头定一次，分几段画也不会错位
    build(m, t);
    for (int y = 0; y < H; y++) { from[y] = valid ? W : 0; to[y] = valid ? -1 : W - 1; }
    if (valid) for (int i = 0; i < n || i < np; i++) {
      if (i < n && i < np && same(S[i], P[i])) continue;
      if (i < n) mark(S, S[i]);
      if (i < np) mark(P, P[i]);
    }
    memcpy(P, S, sizeof(Shape) * n); np = n;
    next = 0; busy = true;
  }
  while (next < H) {
    int y = next++;
    if (from[y] > to[y]) continue;
    row(y, buf, from[y], to[y]);
    disp::pushRow(from[y], y, to[y] - from[y] + 1, buf + from[y]);
    if (micros() - t0 > budget_us) return false;
  }
  valid = true; busy = false;
  return true;
}
}  // namespace face
