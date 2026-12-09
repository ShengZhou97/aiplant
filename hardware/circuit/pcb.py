"""控制板 PCB 布局：按功能分区摆器件（第 6 步，2026-12-09）

板子 150 × 100 mm，竖着贴在控制盒左壁、两个泵的上方（cad/layout.py 里的“控制板”）。
人自己用电烙铁焊，所以器件都是能手焊的封装（0805、SOT-23、SOD-123、SOIC-16、TO-252、直插插座）。

分区（板子坐标 mm，原点左下角，y 向上；板子装好后 y 大的一边朝上）：
- 下边：7 个螺丝端子（12V 输入、PTC、加热垫、温控器、蠕动泵、气泵、灯），大电流的驱动就在各自端子正上方
- 左边（插座离板边 2mm，XH 外壳不对称，实物会比焊盘多伸出一截）：风扇、振动马达、蜂鸣器、摄像头、降压模块、触摸电极的 XH 插座，小 MOS 驱动在插座右边
- 上边：传感器和屏幕的 XH 插座，上拉电阻在插座下方
- 中间：ESP32-S3 开发板（插在两条 1×22 母座上，横放，天线朝左、USB 朝右）
- 右边：PCF8574 IO 扩展

输入：hardware/circuit/netlist.py（器件 key）、hardware/eda/control/footprints.json（嘉立创EDA 读出的焊盘位置）
输出：hardware/circuit/pcb.json（给 hardware/eda/control/pcb_place.js 用，单位 mil）、docs/pcb_preview.svg（预览 + 飞线）
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import netlist  # noqa: E402

FP = json.loads((ROOT / "hardware/eda/control/footprints.json").read_text(encoding="utf-8"))
MIL = 0.0254
W, H = 150.0, 100.0
HOLES = [(4, 4), (146, 4), (4, 96), (146, 96)]      # M3 安装孔
HOLE_D, HOLE_KEEP = 3.2, 3.6                         # 孔径、孔中心到器件的最小距离

# 器件占地（相对封装原点、0 度、mm）。插座按实物外形留，其余按焊盘外框加 0.25mm
COURTYARD = {
    "CONN-TH_P5.00_KF301-5.0-2P": (-5.1, -4.2, 5.1, 4.2),
    "CONN-TH_4P-P2.50-XH2.54-4P": (-6.2, -4.6, 6.2, 3.4),
    "CONN-TH_XH-3A": (-4.95, -4.6, 4.95, 3.4),
    "CONN-TH_B2B-XH-A-LF-SN": (-3.7, -4.6, 3.7, 3.4),
    "CAP-SMD_BD6.3-L6.6-W6.6-FD": (-4.6, -3.55, 4.6, 3.55),     # 电解电容罐体 6.6×6.6，焊盘伸出两边
}
DEVKIT = "CONN-TH_ESP32-S3-DEVKITC-1U-N8"


def rot(x, y, r):
    a = math.radians(r)
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))


def pads_of(fp: str, x, y, r):
    out = []
    for p in FP["footprints"][fp]:
        dx, dy = rot(p["x"] * MIL, p["y"] * MIL, r)
        s = p["pad"]
        if s[0] in ("ELLIPSE",):
            w = h = s[1] * MIL
        else:
            w, h = s[1] * MIL, s[2] * MIL
        if (r + p["rot"]) % 180:
            w, h = h, w
        out.append({"n": p["n"], "x": x + dx, "y": y + dy, "w": w, "h": h, "th": p["hole"] is not None})
    return out


def box_rot(b, r):
    pts = [rot(b[0], b[1], r), rot(b[2], b[3], r), rot(b[0], b[3], r), rot(b[2], b[1], r)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def courtyards(fp: str, x, y, r) -> list[tuple]:
    if fp == DEVKIT:        # 开发板架在母座上，只算两条母座的占地，开发板下面还能放贴片
        bs = [(-12.7, -28.2, -10.2, 28.2), (10.2, -28.2, 12.7, 28.2)]
    elif fp in COURTYARD:
        bs = [COURTYARD[fp]]
    else:
        ps = pads_of(fp, 0, 0, 0)
        bs = [(min(p["x"] - p["w"] / 2 for p in ps) - 0.25, min(p["y"] - p["h"] / 2 for p in ps) - 0.25,
               max(p["x"] + p["w"] / 2 for p in ps) + 0.25, max(p["y"] + p["h"] / 2 for p in ps) + 0.25)]
    out = []
    for b in bs:
        bx = box_rot(b, r)
        out.append((x + bx[0], y + bx[1], x + bx[2], y + bx[3]))
    return out


# ======================================================================
#  摆放（key → (x, y, 角度)）
# ======================================================================

def layout() -> dict[str, tuple]:
    P: dict[str, tuple] = {}

    # ---- 下边：螺丝端子一排，y = 6 ----
    def lowside_bottom(name, xc, diode=True):
        """小电流低边开关（AO3400A），端子在下，二极管、MOS、电阻往上叠"""
        P[f"{name}.J"] = (xc, 6, 0)
        if diode:
            P[f"{name}.D"] = (xc, 13, 0)
        P[f"{name}.Q"] = (xc + 2.5, 18, 90)
        P[f"{name}.Rg"] = (xc + 3.6, 23, 90)
        P[f"{name}.Rpd"] = (xc + 0.6, 23, 90)

    def driver_bottom(name, xc):
        """大电流：TO-252 散热焊盘（漏极）朝下靠近端子，驱动芯片在上"""
        P[f"{name}.J"] = (xc, 6, 0)
        P[f"{name}.Q"] = (xc, 18, 270)
        P[f"{name}.Rg"] = (xc + 2.3, 25.5, 90)
        P[f"{name}.Rpd"] = (xc + 5, 25.5, 90)
        P[f"{name}.U"] = (xc, 30, 180)
        P[f"{name}.C2"] = (xc + 3.5, 33.5, 0)
        P[f"{name}.C1"] = (xc + 3.5, 36.5, 0)
        P[f"{name}.Rin"] = (xc - 3.5, 33.5, 90)

    # 蠕动泵：联锁插座 J20 和泵端子 J21 挨着
    P["pump.JP"] = (35, 6, 0)
    P["pump.J"] = (20, 6, 0)
    P["pump.D"] = (35, 13, 0)
    P["pump.Q"] = (37.5, 18, 90)
    P["pump.Rpd"] = (30.5, 18, 90)
    P["pump.Rs"] = (33, 23.5, 0)
    P["pump.Ren"] = (23.5, 14, 90)
    P["pump.Rdir"] = (20, 14, 90)
    lowside_bottom("LED", 48, diode=False)
    lowside_bottom("AIR", 60)
    P["th.J"] = (72, 6, 0)
    driver_bottom("HEAT", 85)
    driver_bottom("PTC", 99)
    # 12V 输入：端子、TVS、两个 100µF
    P["in.J"] = (113, 6, 0)
    P["in.D"] = (113, 13.5, 0)
    P["in.C1"] = (113, 21, 0)
    P["in.C2"] = (113, 29, 0)

    # ---- 左边：XH 插座竖排，x = 5 ----
    def lowside_left(name, yc, diode=True, tach=False):
        P[f"{name}.J"] = (7, yc, 270)
        if diode:
            P[f"{name}.D"] = (12.5, yc, 90)
        P[f"{name}.Q"] = (16.5, yc, 0)
        P[f"{name}.Rg"] = (21.5, yc - 1.5, 0)
        P[f"{name}.Rpd"] = (21.5, yc + 1.5, 0)
        if tach:
            P[f"{name}.Rpu"] = (25.5, yc + 3.5, 90)

    lowside_left("BUZ", 20, diode=False)
    lowside_left("VIB", 30)
    lowside_left("FANE", 41.5, tach=True)
    lowside_left("FANC", 53.5, tach=True)
    P["cam.J"] = (7, 64, 270)
    P["buck.J"] = (7, 75, 270)
    P["buck.C"] = (13, 75, 90)
    P["touch.J"] = (7, 86, 270)

    # ---- 中间：开发板横放，天线（1 脚那头）朝左，USB 朝右 ----
    P["mcu.U"] = (70, 64, 90)

    # ---- 上边：传感器 / 屏幕插座，y = 94 ----
    top = [("disp.JA", 17), ("disp.JB", 31), ("co2.J", 45), ("wt.J", 57.5), ("i2c0.J", 70),
           ("i2c1.J1", 84), ("i2c1.J2", 98), ("low.J", 110), ("leak.J", 121)]
    for key, x in top:
        P[key] = (x, 92, 180)
    P["wt.R"] = (57.5, 86, 0)
    P["i2c0.Rsda"] = (67, 86, 90)
    P["i2c0.Rscl"] = (70, 86, 90)
    P["i2c0.C"] = (74, 86, 90)
    P["i2c1.Rsda"] = (89, 86, 90)
    P["i2c1.Rscl"] = (92, 86, 90)
    P["i2c1.C"] = (96, 86, 90)
    P["low.R"] = (110, 86, 0)
    P["leak.R"] = (121, 86, 0)

    # ---- 右边：PCF8574 ----
    P["pcf.U"] = (128, 60, 0)
    P["pcf.C"] = (128, 69, 0)
    return P


# ======================================================================
#  大电流铜：先手画、锁定，再让自动布线绕开
#  PTC 约 4A（启动约 8A）、加热垫约 2.5A；自动布线会把地走成细线、用 0.3mm 过孔，扛不住
# ======================================================================

def power_copper(P) -> dict:
    tracks, vias = [], []
    # 12V 母线：顶层，端子排下方（板边和端子焊盘之间），接 12V 输入、PTC、加热垫端子的 1 脚
    xs = [P["HEAT.J"][0] - 2.5, P["PTC.J"][0] - 2.5, P["in.J"][0] - 2.5]
    tracks.append({"net": "12V", "layer": 1, "w": 2.5, "pts": [(xs[0], 6), (xs[0], 2.5), (xs[2], 2.5), (xs[2], 6)]})
    tracks.append({"net": "12V", "layer": 1, "w": 2.5, "pts": [(xs[1], 2.5), (xs[1], 6)]})
    # MOS 源极：顶层宽铜连到 4 个大过孔（0.5/1.0mm），底层 2.5mm 地线回到 12V 输入端子的地（嘉立创默认规则线宽上限 100mil）
    for name in ("HEAT", "PTC"):
        x, y, _ = P[f"{name}.Q"]
        sx, sy = x - 2.27, y + 3.29                 # TO-252 转 270° 后源极（3 脚）的位置
        tracks.append({"net": "GND", "layer": 1, "w": 2.2, "pts": [(sx, sy), (sx - 4.1, sy)]})
        for dx in (-3.9, -2.4):
            for dy in (-0.7, 0.7):
                vias.append({"net": "GND", "x": round(sx + dx, 2), "y": round(sy + dy, 2), "hole": 0.5, "dia": 1.0})
    hx = P["HEAT.Q"][0] - 2.27 - 3.15
    gy = P["PTC.Q"][1] + 3.29
    jx = P["in.J"][0] + 2.5
    tracks.append({"net": "GND", "layer": 2, "w": 2.5, "pts": [(hx, gy), (jx - 7.5, gy), (jx, gy - 7.5), (jx, 6)]})
    return {"tracks": tracks, "vias": vias}


# 插座用途：印在底层丝印（底面没有器件，地方大），焊接和接线时翻过来看
LABELS = {
    "in.J": "12V IN", "PTC.J": "PTC", "HEAT.J": "HEAT PAD", "th.J": "THERMO", "pump.JP": "PUMP",
    "pump.J": "PUMP SW/FLOAT", "LED.J": "LED", "AIR.J": "AIR", "BUZ.J": "BUZZER", "VIB.J": "VIBRATE",
    "FANE.J": "FAN EXH", "FANC.J": "FAN CIRC", "cam.J": "CAM 5V", "buck.J": "BUCK", "touch.J": "TOUCH",
    "disp.JA": "LCD A", "disp.JB": "LCD B", "co2.J": "CO2", "wt.J": "W.TEMP", "i2c0.J": "AHT IN",
    "i2c1.J1": "AHT OUT", "i2c1.J2": "SGP40", "low.J": "FLOAT LOW", "leak.J": "LEAK",
}


def labels(P) -> list[dict]:
    out = []
    for key, text in LABELS.items():
        x, y, r = P[key]
        if x < 10:                       # 左边竖排的插座：字写在插座右边
            out.append({"text": text, "x": x + 5.5, "y": y, "rot": 0})
        elif y < 10:                     # 下边端子：字写在端子上方
            out.append({"text": text, "x": x, "y": y + 5.2, "rot": 0})
        else:                            # 上边插座：字写在插座下方
            out.append({"text": text, "x": x, "y": y - 5.0, "rot": 0})
    out.append({"text": "AIPLANT CONTROL V1  2026-12", "x": 75, "y": 45, "rot": 0})
    return out


def _seg_rect_gap(a, b, r):
    """线段 ab 到矩形 r(x0,y0,x1,y1) 的最近距离（采样近似，够用）"""
    best = 1e9
    for i in range(41):
        t = i / 40
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        dx = max(r[0] - x, 0, x - r[2])
        dy = max(r[1] - y, 0, y - r[3])
        best = min(best, math.hypot(dx, dy))
    return best


def check_copper(placed, cu) -> list[str]:
    errors = []
    pads = []
    for c in placed:
        for p in c["pads"]:
            pads.append((c["ref"], p, c["nets"].get(p["n"]), (p["x"] - p["w"] / 2, p["y"] - p["h"] / 2, p["x"] + p["w"] / 2, p["y"] + p["h"] / 2)))
    for t in cu["tracks"]:
        for a, b in zip(t["pts"], t["pts"][1:]):
            for ref, p, net, r in pads:
                if not (p["th"] or t["layer"] == 1):
                    continue
                g = _seg_rect_gap(a, b, r) - t["w"] / 2
                if net != t["net"] and g < 0.3:
                    errors.append(f"{t['net']} 铜 {a}→{b} 离 {ref}.{p['n']}（{net}）只有 {g:.2f}mm")
        for end in (t["pts"][0], t["pts"][-1]):
            if not any(net == t["net"] and r[0] - 0.01 <= end[0] <= r[2] + 0.01 and r[1] - 0.01 <= end[1] <= r[3] + 0.01
                       for _, p, net, r in pads) and not any(v["net"] == t["net"] and math.dist(end, (v["x"], v["y"])) < 1.2 for v in cu["vias"]):
                # 端点允许落在同网络的另一段铜上
                if not any(end in u["pts"] for u in cu["tracks"] if u is not t and u["net"] == t["net"]) and                         not any(_seg_rect_gap(q0, q1, (end[0], end[1], end[0], end[1])) < 1e-6
                                for u in cu["tracks"] if u is not t and u["net"] == t["net"] for q0, q1 in zip(u["pts"], u["pts"][1:])):
                    errors.append(f"{t['net']} 铜端点 {end} 没接到同网络焊盘")
    for v in cu["vias"]:
        for ref, p, net, r in pads:
            g = _seg_rect_gap((v["x"], v["y"]), (v["x"], v["y"]), r) - v["dia"] / 2
            if net != v["net"] and g < 0.3:
                errors.append(f"过孔 {v['x']},{v['y']} 离 {ref}.{p['n']}（{net}）只有 {g:.2f}mm")
    return errors


# ======================================================================
#  检查和输出
# ======================================================================

def _overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def build():
    comps, _ = netlist.build()
    P = layout()
    refs = FP["refs"]
    placed = []
    errors = []
    for c in comps:
        if c["key"] not in P:
            errors.append(f"{c['ref']}（{c['key']}）没有摆放")
            continue
        x, y, r = P[c["key"]]
        fp = refs[c["ref"]]
        placed.append({"ref": c["ref"], "key": c["key"], "fp": fp, "x": x, "y": y, "rot": r,
                       "pads": pads_of(fp, x, y, r), "cy": courtyards(fp, x, y, r),
                       "nets": c["pins"]})
    for k in P:
        if k not in {c["key"] for c in comps}:
            errors.append(f"摆放表里有不存在的器件 {k}")
    return comps, placed, errors


def check(placed) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    for c in placed:
        for b in c["cy"]:
            if b[0] < 0.3 or b[1] < 0.3 or b[2] > W - 0.3 or b[3] > H - 0.3:
                errors.append(f"{c['ref']} 出了板边 {tuple(round(v, 1) for v in b)}")
            for hx, hy in HOLES:
                nx, ny = min(max(hx, b[0]), b[2]), min(max(hy, b[1]), b[3])
                if math.hypot(nx - hx, ny - hy) < HOLE_KEEP:
                    errors.append(f"{c['ref']} 离安装孔 ({hx},{hy}) 太近")
        for p in c["pads"]:
            if p["n"] not in c["nets"] and c["fp"] != DEVKIT:
                pass
    for i, a in enumerate(placed):
        for b in placed[i + 1:]:
            if any(_overlap(x, y) for x in a["cy"] for y in b["cy"]):
                errors.append(f"{a['ref']}（{a['key']}）和 {b['ref']}（{b['key']}）重叠")
            for pa in a["pads"]:
                for pb in b["pads"]:
                    gx = abs(pa["x"] - pb["x"]) - (pa["w"] + pb["w"]) / 2
                    gy = abs(pa["y"] - pb["y"]) - (pa["h"] + pb["h"]) / 2
                    if max(gx, gy) < 0.3:
                        errors.append(f"焊盘太近：{a['ref']}.{pa['n']} 和 {b['ref']}.{pb['n']}")
    return errors, warns


def ratsnest(placed):
    """每个网络的最小生成树（只用来预览、估计走线难度）"""
    by_net = defaultdict(list)
    for c in placed:
        for p in c["pads"]:
            net = c["nets"].get(p["n"])
            if net:
                by_net[net].append((p["x"], p["y"]))
    lines, total = [], 0.0
    for net, pts in by_net.items():
        if net in ("GND",):        # 地用整面铺铜，不算飞线
            continue
        done, rest = [pts[0]], pts[1:]
        while rest:
            best = min(((a, b) for a in done for b in rest), key=lambda ab: math.dist(*ab))
            lines.append((net, best))
            total += math.dist(*best)
            done.append(best[1])
            rest.remove(best[1])
    return lines, total


def svg(placed, lines) -> str:
    s = 6
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * s + 20}" height="{H * s + 20}" '
           f'viewBox="-10 -10 {W * s + 20} {H * s + 20}" font-family="sans-serif">',
           f'<rect x="0" y="0" width="{W * s}" height="{H * s}" fill="#1f5130" stroke="#000"/>']
    Y = lambda y: (H - y) * s
    for hx, hy in HOLES:
        out.append(f'<circle cx="{hx * s}" cy="{Y(hy)}" r="{HOLE_D / 2 * s}" fill="#fff"/>')
    big = {"12V", "PTC_LS", "HEAT_LS", "5V"}
    for c in placed:
        for b in c["cy"]:
            out.append(f'<rect x="{b[0] * s}" y="{Y(b[3])}" width="{(b[2] - b[0]) * s}" height="{(b[3] - b[1]) * s}" '
                       f'fill="none" stroke="#e8e8a0" stroke-width="0.8"/>')
        for p in c["pads"]:
            col = "#c0c0c0" if p["th"] else "#d4a017"
            out.append(f'<rect x="{(p["x"] - p["w"] / 2) * s}" y="{Y(p["y"] + p["h"] / 2)}" width="{p["w"] * s}" '
                       f'height="{p["h"] * s}" fill="{col}"/>')
        b = c["cy"][0]
        out.append(f'<text x="{(b[0] + b[2]) / 2 * s}" y="{Y((b[1] + b[3]) / 2) + 3}" font-size="9" fill="#fff" '
                   f'text-anchor="middle">{c["ref"]}</text>')
    for net, (a, b) in lines:
        col = "#ff5050" if net in big else "#7fd3ff"
        out.append(f'<line x1="{a[0] * s}" y1="{Y(a[1])}" x2="{b[0] * s}" y2="{Y(b[1])}" stroke="{col}" stroke-width="0.7"/>')
    out.append("</svg>")
    return "\n".join(out)


def to_json(placed, cu) -> dict:
    mil = lambda v: round(v / MIL, 2)
    return {"labels": [{"text": l["text"], "x": mil(l["x"]), "y": mil(l["y"]), "rot": l["rot"]} for l in labels(layout())],
            "copper": {"tracks": [{"net": t["net"], "layer": t["layer"], "w": mil(t["w"]), "pts": [[mil(x), mil(y)] for x, y in t["pts"]]}
                                  for t in cu["tracks"]],
                       "vias": [{"net": v["net"], "x": mil(v["x"]), "y": mil(v["y"]), "hole": mil(v["hole"]), "dia": mil(v["dia"])}
                                for v in cu["vias"]]},
            "board": {"w_mil": W / MIL, "h_mil": H / MIL, "holes_mil": [[x / MIL, y / MIL] for x, y in HOLES],
                      "hole_d_mil": HOLE_D / MIL},
            "parts": [{"ref": c["ref"], "x": round(c["x"] / MIL, 2), "y": round(c["y"] / MIL, 2), "rot": c["rot"],
                       "pads": {p["n"]: [round(p["x"] / MIL, 2), round(p["y"] / MIL, 2)] for p in c["pads"]}}
                      for c in placed]}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    comps, placed, errors = build()
    e2, warns = check(placed)
    errors += e2
    cu = power_copper(layout())
    errors += check_copper(placed, cu)
    lines, total = ratsnest(placed)
    (ROOT / "docs/pcb_preview.svg").write_text(svg(placed, lines), encoding="utf-8")
    if not errors and "--check" not in sys.argv:
        (HERE / "pcb.json").write_text(json.dumps(to_json(placed, cu), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"PCB 布局：{len(placed)}/{len(comps)} 个器件，飞线总长 {total:.0f} mm；错误 {len(errors)} 个")
    for e in errors:
        print("  ✗", e)
    for w in warns:
        print("  ·", w)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
