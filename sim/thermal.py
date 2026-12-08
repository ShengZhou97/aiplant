"""箱体热计算：亚克力内壁会不会结露、需要多大加热功率、换气能除多少湿。

只用 Python 标准库。运行：
    python sim/thermal.py            # 打印报告
    python sim/thermal.py --write    # 同时写入 sim/out/thermal_report.md

模型说明（一维稳态传热，适合判断趋势和量级，不是精确的三维仿真）：
- 壁面传热：内表面对流换热 -> 亚克力导热 ->（双层时）空气夹层 -> 亚克力导热 -> 外表面对流换热
- 内壁温度低于箱内空气露点 => 会结露起雾
- 角落和边框处比平板更冷，实际结露会更早出现，所以判定时留 1°C 余量
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

# ---------- 物性与经验参数（来源见每行注释） ----------
K_ACRYLIC = 0.19       # W/(m·K)，PMMA 导热系数，常见手册值 0.17–0.20
K_XPS = 0.034          # W/(m·K)，挤塑聚苯板（XPS）导热系数，常见值 0.030–0.035
H_OUT = 8.0            # W/(m²·K)，室内静止空气自然对流 + 辐射，外表面常用 7–9
H_IN_STILL = 8.0       # W/(m²·K)，箱内无风扇
H_IN_FAN = 15.0        # W/(m²·K)，箱内循环风扇低速吹拂壁面（弱强制对流，量级估计）
R_AIR_GAP_10MM = 0.15  # m²·K/W，10mm 竖直空气夹层热阻，建筑热工常用值约 0.15
RHO_AIR = 1.2          # kg/m³
CP_AIR = 1005.0        # J/(kg·K)
DEW_MARGIN_C = 1.0     # 判定余量：角落、边框比平板冷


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
        q = self.u_value(h_in) * (t_in - t_out)
        return t_in - q / h_in


WALLS = {
    "单层亚克力 3mm": Wall("单层亚克力 3mm", 0.003 / K_ACRYLIC),
    "单层亚克力 5mm": Wall("单层亚克力 5mm", 0.005 / K_ACRYLIC),
    "双层亚克力 3mm+10mm空气+3mm": Wall("双层亚克力 3mm+10mm空气+3mm", 2 * 0.003 / K_ACRYLIC + R_AIR_GAP_10MM),
    "XPS 保温板 20mm（不透明）": Wall("XPS 保温板 20mm（不透明）", 0.020 / K_XPS),
}

# ---------- 箱体几何：直接读 cad/params.json，保证和 CAD 一致 ----------
import json

_P = json.loads((Path(__file__).resolve().parent.parent / "cad" / "params.json").read_text(encoding="utf-8"))
BOX_W, BOX_D, BOX_H = (_P["box"][k] / 1000 for k in ("w", "d", "h"))   # m，外形
_grow_h = _P["zones"]["lamp_z"] - _P["zones"]["root_top_z"] - _P["zones"]["deck_thickness"]
BOX_VOLUME_M3 = ((_P["box"]["w"] - 2 * _P["wall"]["double_acrylic"])
                 * (_P["box"]["d"] - _P["wall"]["double_acrylic"] - _P["wall"]["xps"])
                 * _grow_h) / 1e9                                       # 生长区空气体积


def areas() -> dict[str, float]:
    side = BOX_W * BOX_H
    top = BOX_W * BOX_D
    return {
        "前板": side, "左板": side, "右板": side, "后板": side,
        "顶板": top, "底板": top,
    }


# 两种构造方案：每块板用什么材料
SCHEMES = {
    "A 全单层亚克力 5mm": {k: "单层亚克力 5mm" for k in areas()},
    "B 推荐：前/左/右双层亚克力，后/顶/底 XPS": {
        "前板": "双层亚克力 3mm+10mm空气+3mm",
        "左板": "双层亚克力 3mm+10mm空气+3mm",
        "右板": "双层亚克力 3mm+10mm空气+3mm",
        "后板": "XPS 保温板 20mm（不透明）",
        "顶板": "XPS 保温板 20mm（不透明）",
        "底板": "XPS 保温板 20mm（不透明）",
    },
}


def ua_w_per_k(scheme: dict[str, str], h_in: float) -> float:
    return sum(a * WALLS[scheme[name]].u_value(h_in) for name, a in areas().items())


def report() -> str:
    out: list[str] = []
    w = out.append
    w("# 箱体热计算报告\n")
    w("由 `sim/thermal.py` 生成。一维稳态模型，用于判断趋势和量级。\n")

    # 1. 结露
    w("## 1. 透明壁会不会起雾\n")
    w(f"判定：内壁温度 < 露点 + {DEW_MARGIN_C}°C 余量 → 有起雾风险。\n")
    cases = [
        ("白天", 22.0, 10.0), ("夜间", 18.0, 10.0), ("寒冷夜间", 18.0, 5.0),
    ]
    rhs = [70, 80, 90]
    w("| 工况 | 箱内 | 室外 | 墙体 | 箱内风扇 | 内壁温度 | " + " | ".join(f"RH{r}% 露点" for r in rhs) + " |")
    w("|---|---|---|---|---|---|" + "---|" * len(rhs))
    for label, t_in, t_out in cases:
        for wall_name in ["单层亚克力 5mm", "双层亚克力 3mm+10mm空气+3mm"]:
            for fan, h_in in [("无", H_IN_STILL), ("有", H_IN_FAN)]:
                ts = WALLS[wall_name].inner_surface_c(t_in, t_out, h_in)
                cells = []
                for rh in rhs:
                    dp = dew_point_c(t_in, rh)
                    mark = "❌ 起雾" if ts < dp + DEW_MARGIN_C else "✅"
                    cells.append(f"{dp:.1f}°C {mark}")
                w(f"| {label} | {t_in:.0f}°C | {t_out:.0f}°C | {wall_name} | {fan} | {ts:.1f}°C | " + " | ".join(cells) + " |")
    w("")

    # 2. 加热功率
    w("## 2. 需要多大加热功率\n")
    w("| 构造 | UA（W/K） | 白天 22/10°C 散热 | 夜间 18/10°C 散热 | 寒冷夜间 18/5°C 散热 |")
    w("|---|---|---|---|---|")
    for name, scheme in SCHEMES.items():
        ua = ua_w_per_k(scheme, H_IN_FAN)
        w(f"| {name} | {ua:.2f} | {ua * 12:.0f} W | {ua * 8:.0f} W | {ua * 13:.0f} W |")
    w("\n说明：白天 LED 的发热会抵消一大部分散热；夜间关灯，全部靠加热器。"
      "加热器功率按“寒冷夜间”再乘 1.5 倍余量选取。\n")

    # 3. 换气除湿
    w("## 3. 换气能除多少湿\n")
    ah_in = abs_humidity_g_m3(22, 75)
    ah_out = abs_humidity_g_m3(10, 60)
    per_exchange = (ah_in - ah_out) * BOX_VOLUME_M3
    w(f"- 箱内 22°C / RH75% 含水 {ah_in:.1f} g/m³；室外 10°C / RH60% 含水 {ah_out:.1f} g/m³")
    w(f"- 箱内空气约 {BOX_VOLUME_M3 * 1000:.0f} L，**每换一次气可带走约 {per_exchange:.2f} g 水**")
    w("- 一株番茄每天蒸腾多少水与株龄、光照有关，这里按 **50–150 g/天** 估计（待实测）\n")
    w("| 每天蒸腾 | 需要换气次数 | 平均风量 | 换气带走的热量 |")
    w("|---|---|---|---|")
    for g_day in (50, 100, 150):
        n_day = g_day / per_exchange
        n_hr = n_day / 24
        flow_l_min = BOX_VOLUME_M3 * 1000 * n_hr / 60
        heat_w = RHO_AIR * CP_AIR * BOX_VOLUME_M3 * n_hr / 3600 * 12
        w(f"| {g_day} g | {n_hr:.1f} 次/小时 | {flow_l_min:.1f} L/分钟 | {heat_w:.1f} W |")
    w("\n结论：用房间的冷空气换气就能除湿，所需风量很小，带走的热量也只有几瓦。"
      "40mm 小风扇间歇运行即可。\n")

    # 4. 呼吸补 CO2
    w("## 4. 呼吸补 CO₂\n")
    exhaled_co2 = 0.04
    for target in (800, 1000):
        need_l = (target - 400) * 1e-6 * BOX_VOLUME_M3 * 1000
        breath_l = need_l / exhaled_co2
        w(f"- 从 400ppm 提到 {target}ppm：需要纯 CO₂ {need_l * 1000:.0f} mL，约等于呼气 **{breath_l:.2f} L**（一口正常呼气约 0.5 L）")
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
