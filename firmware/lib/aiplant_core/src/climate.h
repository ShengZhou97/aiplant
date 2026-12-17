// 空气里的物理（M4，F10 防雾）。公式出处：docs/review-physics.md §4、sim/thermal.py。

#pragma once
#include <math.h>

namespace climate {

// Magnus 公式的两个常数（review-physics.md §4.3）
constexpr float MAG_A = 17.62f, MAG_B = 243.12f;
// 内壁温度 = 箱内 − (U / h_in) × (箱内 − 室温)。U = 4.88、h_in = 15（有循环风扇）→ 0.325
// 出处：review-physics.md §4.2 例题；h_in 是估计值，到货实测（review-physics.md 第 262 行）
constexpr float WALL_RATIO = 4.88f / 15.0f;
constexpr float DEW_MARGIN_C = 1.0f;   // 露点要比内壁再低 1°C（§4.4，角落更冷）

inline float dewPointC(float t_c, float rh_pct) {
  float g = logf(rh_pct / 100.0f) + MAG_A * t_c / (MAG_B + t_c);
  return MAG_B * g / (MAG_A - g);
}

inline float wallC(float t_in, float t_room) { return t_in - WALL_RATIO * (t_in - t_room); }

// 不起雾的最高湿度（%）：露点 = 内壁 − 余量 时的湿度。反解 Magnus：
//   ln(RH/100) = γ(露点) − A·T/(B+T)，γ(Td) = A·Td/(B+Td)
inline float fogLimitRh(float t_in, float t_room) {
  float td = wallC(t_in, t_room) - DEW_MARGIN_C;
  float rh = 100.0f * expf(MAG_A * td / (MAG_B + td) - MAG_A * t_in / (MAG_B + t_in));
  return rh > 100 ? 100 : rh;
}

}  // namespace climate
