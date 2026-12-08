"""箱体热计算：亚克力前门会不会起雾、需要多大加热功率、换气能除多少湿、吹多少气能补够 CO₂。

只用 Python 标准库。尺寸和材料读取 cad/params.json，与 CAD 保持一致。运行：
    python sim/thermal.py            # 打印报告
    python sim/thermal.py --write    # 同时写入 sim/out/thermal_report.md

模型说明（一维稳态传热，适合判断趋势和量级，不是精确的三维仿真）：
- 壁面传热：内表面对流换热 -> 墙体各层导热 -> 外表面对流换热
- 内壁温度低于“箱内露点 + 余量” => 有起雾风险
- 角落和边框比平板更冷，所以判定时留 1°C 余量
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

# ---------- 物性与经验参数（来源见每行注释） ----------
K_ACRYLIC = 0.19       # W/(m·K)，PMMA 导热系数，常见手册值 0.17–0.20
K_XPS = 0.034          # W/(m·K)，挤塑聚苯板（XPS），常见值 0.030–0.035
K_WOOD = 0.13          # W/(m·K)，中密度板（MDF），常见值 0.12–0.15
H_OUT = 8.0            # W/(m²·K)，室内静止空气自然对流 + 辐射，外表面常用 7–9
H_IN_STILL = 8.0       # W/(m²·K)，箱内无风扇
H_IN_FAN = 15.0        # W/(m²·K)，循环风扇低速，壁面附近有弱气流（量级估计）
H_IN_FAN_ON_DOOR = 25.0  # W/(m²·K)，风扇正对前门吹（估计值，搭建后实测验证）
RHO_AIR = 1.2          # kg/m³
CP_AIR = 1005.0        # J/(kg·K)
DEW_MARGIN_C = 1.0     # 判定余量
RH_LIMIT = 70          # 设计湿度上限（%）
DAY_SET_C = 22         # 白天箱内目标温度
NIGHT_SET_C = 15       # 夜间箱内目标温度（番茄夜温 15°C 可以接受，省一大半夜间加热）
ROOT_SET_C = 21        # 营养液目标温度
LAMP_HEAT_IN_W = 10    # 开灯时留在箱内的热量（估计：散热片在箱外，光照到植物和箱壁后变成热；第 4 步按灯板功率更新）
PAD_W = 30             # 水箱下加热垫功率（设计值，只管根温）
PTC_W = 40             # 循环风扇前的暖风 PTC 发热片功率（设计值，管空气温度）

# ---------- 几何与材料：读 cad/params.json ----------
P = json.loads((Path(__file__).resolve().parent.parent / "cad" / "params.json").read_text(encoding="utf-8"))
T_ACR = P["acrylic_t"] / 1000
T_WOOD = P["wood_t"] / 1000
# 商家给的是内径；外形 = 内径 + 板厚
W = P["box"]["inner_w"] / 1000 + 2 * T_ACR
D = P["box"]["inner_d"] / 1000 + 2 * T_ACR
H = P["box"]["inner_h"] / 1000 + 2 * T_WOOD
T_XPS = P["ext_insulation"]["xps_t"] / 1000
R = P["reservoir"]
_inner_w = W - 2 * T_ACR
_inner_d = D - 2 * T_ACR
_inner_h = H - 2 * T_WOOD
AIR_VOLUME_M3 = _inner_w * _inner_d * _inner_h - (R["w"] * R["d"] * (R["h"] + R["lid_t"])) / 1e9


def saturation_vp_hpa(t_c: float) -> float:
    """Magnus 公式，饱和水汽压（hPa）。"""
    return 6.112 * math.exp(17.62 * t_c / (243.12 + t_c))


def dew_point_c(t_c: float, rh_pct: float) -> float:
    gamma = math.log(rh_pct / 100.0) + 17.62 * t_c / (243.12 + t_c)
    return 243.12 * gamma / (17.62 - gamma)


def abs_humidity_g_m3(t_c: float, rh_pct: float) -> float:
    e_hpa = saturation_vp_hpa(t_c) * rh_pct / 100.0
    return 216.7 * e_hpa / (273.15 + t_c)


@dataclass
class Wall:
    name: str
    layers_r: float  # 墙体本身热阻（不含内外表面），m²·K/W

    def u_value(self, h_in: float) -> float:
        return 1.0 / (1.0 / h_in + self.layers_r + 1.0 / H_OUT)

    def inner_surface_c(self, t_in: float, t_out: float, h_in: float) -> float:
        return t_in - self.u_value(h_in) * (t_in - t_out) / h_in


ACRYLIC = Wall(f"单层亚克力 {P['acrylic_t']}mm", T_ACR / K_ACRYLIC)
ACRYLIC_XPS = Wall(f"亚克力 + 外贴 XPS {P['ext_insulation']['xps_t']}mm", T_ACR / K_ACRYLIC + T_XPS / K_XPS)
WOOD = Wall(f"密度板 {P['wood_t']}mm", T_WOOD / K_WOOD)

FACE_AREA = {"前门": W * H, "左": D * H, "右": D * H, "后": W * H, "顶": W * D, "底": W * D}
SCHEMES = {
    "A 采用：不加任何板子，四面透明": {"前门": ACRYLIC, "左": ACRYLIC, "右": ACRYLIC, "后": ACRYLIC, "顶": WOOD, "底": WOOD},
    "B 备选：左、右、后外贴 XPS（以后想省电再加）": {
        "前门": ACRYLIC, "左": ACRYLIC_XPS, "右": ACRYLIC_XPS, "后": ACRYLIC_XPS, "顶": WOOD, "底": WOOD},
}


def ua(scheme: dict[str, Wall], h_in: float) -> float:
    return sum(FACE_AREA[f] * wall.u_value(h_in) for f, wall in scheme.items())


def max_rh_no_fog(t_in: float, t_surface: float) -> float:
    lo, hi = 1.0, 100.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if dew_point_c(t_in, mid) < t_surface - DEW_MARGIN_C:
            lo = mid
        else:
            hi = mid
    return lo


CASES = [("白天", DAY_SET_C, 10.0), ("夜间", NIGHT_SET_C, 10.0), ("寒冷夜间", NIGHT_SET_C, 5.0)]
# 水箱露在空气中的面积（四个侧面 + 盖子），用来估算营养液能给空气多少热
RES_AIR_AREA_M2 = (2 * (R["w"] + R["d"]) * R["h"] + R["w"] * R["d"]) / 1e6
FANS = [("无风扇", H_IN_STILL), ("普通循环风扇", H_IN_FAN), ("风扇正对前门", H_IN_FAN_ON_DOOR)]


def report() -> str:
    out: list[str] = []
    w = out.append
    w("# 箱体热计算报告\n")
    w(f"由 `sim/thermal.py` 生成。一维稳态模型，用于判断趋势和量级。箱体：{P['box']['source']}。\n")
    w(f"冬天按室温 10°C（最冷 5°C）、无空调设计；夏天有空调。箱内空气约 {AIR_VOLUME_M3 * 1000:.0f} L。\n")

    w(f"## 1. {ACRYLIC.name}：不起雾的湿度上限\n")
    w("四面都是单层亚克力：前门有风扇正对着吹，其余三面按“普通循环风扇”看。\n")
    w(f"表中数字：湿度不超过这个值，亚克力内壁就不会起雾（已留 {DEW_MARGIN_C}°C 余量）。\n")
    w("| 工况 | 箱内 | 室外 | " + " | ".join(n for n, _ in FANS) + " |")
    w("|---|---|---|" + "---|" * len(FANS))
    worst = {n: 100.0 for n, _ in FANS}
    for label, t_in, t_out in CASES:
        cells = []
        for n, h in FANS:
            ts = ACRYLIC.inner_surface_c(t_in, t_out, h)
            rh = max_rh_no_fog(t_in, ts)
            worst[n] = min(worst[n], rh)
            cells.append(f"{rh:.0f}%（内壁 {ts:.1f}°C）")
        w(f"| {label} | {t_in:.0f}°C | {t_out:.0f}°C | " + " | ".join(cells) + " |")
    ok = worst["普通循环风扇"] >= RH_LIMIT
    w(f"\n**结论**：设计湿度上限 {RH_LIMIT}%。有循环风扇时，最不利工况的上限是 {worst['普通循环风扇']:.0f}%，"
      + ("四面亚克力在所有冬天工况都不起雾。" if ok else "仍有起雾风险，需要风扇正对前门或其他措施。")
      + f"风扇正对前门时上限可达 {worst['风扇正对前门']:.0f}%（该换热系数是估计值，需实测）。\n")

    w("## 2. 需要多大加热功率\n")
    w(f"白天箱内 {DAY_SET_C}°C，夜间 {NIGHT_SET_C}°C（夜温调低能省一大半加热）。\n")
    w(f"| 构造 | UA（W/K） | 白天 {DAY_SET_C}/10°C | 夜间 {NIGHT_SET_C}/10°C | 寒冷夜间 {NIGHT_SET_C}/5°C |")
    w("|---|---|---|---|---|")
    for name, scheme in SCHEMES.items():
        u = ua(scheme, H_IN_FAN)
        w(f"| {name} | {u:.2f} | {u * (DAY_SET_C - 10):.0f} W | {u * (NIGHT_SET_C - 10):.0f} W "
          f"| {u * (NIGHT_SET_C - 5):.0f} W |")

    w("\n### 2.1 只加热营养液，能不能把空气也暖起来？不能\n")
    k_wa = RES_AIR_AREA_M2 * H_IN_FAN
    w(f"水箱露在空气中的面积约 {RES_AIR_AREA_M2:.2f} m²，营养液传给空气的能力约 {k_wa:.1f} W/K。"
      f"营养液保持 {ROOT_SET_C}°C 时（方案 A）：\n")
    u = ua(SCHEMES["A 采用：不加任何板子，四面透明"], H_IN_FAN)
    w("| 工况 | 空气需要 | 营养液给空气 | 灯在箱内的热 | 暖风 PTC 要补 | 结论 |")
    w("|---|---|---|---|---|---|")
    for label, t_in, t_out, lamp in [("白天（开灯）", DAY_SET_C, 10, LAMP_HEAT_IN_W),
                                     ("夜间", NIGHT_SET_C, 10, 0), ("寒冷夜间", NIGHT_SET_C, 5, 0)]:
        need = u * (t_in - t_out)
        from_water = max(0.0, k_wa * (ROOT_SET_C - t_in))
        ptc = max(0.0, need - from_water - lamp)
        ok = f"✅ {PTC_W} W 够用" if ptc <= PTC_W else f"❌ {PTC_W} W 不够"
        w(f"| {label} | {need:.0f} W | {from_water:.0f} W | {lamp} W | **{ptc:.0f} W** | {ok} |")
    w(f"\n结论：加热垫（{PAD_W} W）只负责根温；空气靠**循环风扇前的暖风 PTC 发热片（{PTC_W} W）**。"
      "想靠营养液暖空气，就得把营养液烧到 30°C 以上，会伤根。"
      "白天营养液比空气凉，反而从空气吸热（表中记 0）。灯在箱内的热量是估计值。\n")

    w("## 3. 换气能不能除湿\n")
    w("换气能除湿的前提：房间空气每立方米的**含水量**比箱内低（不是看湿度百分比）。\n")
    w("| 房间情况 | 房间含水量 | 箱内情况 | 箱内含水量 | 每换一次气带走 | 结论 |")
    w("|---|---|---|---|---|---|")
    for label, t, rh, t_box in [("冬天无空调 10°C / 60%", 10, 60, 22),
                                ("夏天开空调 26°C / 55%", 26, 55, 27),
                                ("夏天不开空调 30°C / 70%", 30, 70, 31)]:
        ah = abs_humidity_g_m3(t, rh)
        box_ah = abs_humidity_g_m3(t_box, RH_LIMIT)
        per = (box_ah - ah) * AIR_VOLUME_M3
        verdict = "✅ 有效" if per > 0.05 else "❌ 换进来更湿，不能换气"
        w(f"| {label} | {ah:.1f} g/m³ | {t_box}°C / {RH_LIMIT}% | {box_ah:.1f} g/m³ | {per:.2f} g | {verdict} |")
    w("\n夏天箱内温度接近室温（灯的热量会让箱内比房间高约 1°C，这里按此估计）。")
    w("\n一株番茄每天蒸腾约 50–150 g（估计，待实测）。盖严水箱盖可以去掉营养液表面的蒸发。"
      "冬天每换一次气能带走约 0.1–0.2 g 水，换气风扇间歇运行即可。\n")

    w("## 4. 呼吸补 CO₂\n")
    for target in (800, 1000):
        need_l = (target - 400) * 1e-6 * AIR_VOLUME_M3 * 1000
        w(f"- 从 400ppm 提到 {target}ppm：需要纯 CO₂ {need_l * 1000:.0f} mL，约等于呼气 **{need_l / 0.04:.2f} L**"
          "（一口正常呼气约 0.5 L）")
    w("")
    return "\n".join(out)


if __name__ == "__main__":
    text = report()
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    if "--write" in sys.argv:
        path = Path(__file__).parent / "out" / "thermal_report.md"
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"\n已写入 {path}")
