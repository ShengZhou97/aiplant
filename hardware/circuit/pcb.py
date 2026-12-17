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
    "IND-SMD_L12.5-W12.5": (-7.2, -6.5, 7.2, 6.5),               # 33µH 功率电感本体 12.5×12.5
    "HDR-TH_22P-P2.54-V-F": (-28.0, -1.3, 28.0, 1.3),            # 1×22 母座本体
}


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
    if fp in COURTYARD:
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

    # ---- 下边：端子一排，y = 6 ----
    def lowside_bottom(name, xc, diode=True):
        """小电流低边开关（AO3400A），端子在下，二极管、MOS、电阻往上叠"""
        P[f"{name}.J"] = (xc, 6, 0)
        if diode:
            P[f"{name}.D"] = (xc, 13, 0)
        P[f"{name}.Q"] = (xc + 2.5, 18, 90)
        P[f"{name}.Rg"] = (xc + 3.6, 23, 90)
        P[f"{name}.Rpd"] = (xc + 0.6, 23, 90)

    def driver_bottom(name, xc, rin=True):
        """大电流：TO-252 散热焊盘（漏极）朝下靠近端子，驱动芯片 UCC27517A 在上"""
        P[f"{name}.J" if name != "pump" else "pump.JP"] = (xc, 6, 0)
        P[f"{name}.Q"] = (xc, 18, 270)
        P[f"{name}.Rg"] = (xc + 2.3, 25.5, 90)
        P[f"{name}.Rpd" if name != "pump" else "pump.Rpd2"] = (xc + 5, 25.5, 90)
        P[f"{name}.U"] = (xc, 30, 180)
        P[f"{name}.C2"] = (xc + 3.5, 33.5, 0)
        P[f"{name}.C1"] = (xc + 3.5, 36.5, 0)
        if rin:
            P[f"{name}.Rin"] = (xc - 3.5, 33.5, 90)

    # 蠕动泵：控制插座 J21（方向开关 + 高水位浮球）在左，泵端子 J22 和驱动在右
    P["pump.J"] = (20, 6, 0)
    P["pump.Ren"] = (23.5, 14, 90)
    P["pump.Rdir"] = (20, 14, 90)
    driver_bottom("pump", 36, rin=False)
    P["pump.Rpd"] = (32.5, 33.5, 90)          # UCC 输入下拉（PUMP_G）
    P["pump.Rs"] = (32.5, 38.5, 90)           # PUMP_G → ESP32 读高水位
    P["pump.D"] = (44, 15, 90)                # SS34 续流，紧挨泵端子
    lowside_bottom("LED", 50, diode=False)
    lowside_bottom("AIR", 62)
    driver_bottom("HEAT", 77)
    driver_bottom("PTC", 92)
    # 12V 输入：端子、TVS、两个 100µF
    P["in.J"] = (108, 6, 0)
    P["in.D"] = (108, 13.5, 0)
    P["in.C1"] = (108, 21, 0)
    P["in.C2"] = (108, 29, 0)

    # ---- 右下：5V 降压 LM2596S-5.0，按数据手册 Layout 要点 ----
    # 1–5 脚朝下（y≈17），散热焊盘（= 地）朝上；输入电容、续流二极管紧挨 1、2 脚，
    # “输入电容 → 1 脚 → 2 脚 → 二极管 → 地 → 输入电容”这个开关环路最小（手画铜，见 power_copper）
    P["buck.U"] = (128, 22, 90)
    P["buck.Cin"] = (118.5, 11.5, 270)        # 100µF：+ 在上（y≈14.2），地在下
    P["buck.Cin2"] = (124.6, 12.8, 270)       # 10µF 陶瓷：正对 1 脚下面
    P["buck.D"] = (128, 10.5, 270)            # SS34：阴极（开关节点）朝上
    P["buck.L"] = (140.5, 15, 270)            # 33µH：1 脚（开关节点）在下
    P["buck.Co1"] = (141, 28, 90)             # 100µF：+ 朝下紧挨电感 2 脚
    P["buck.Co2"] = (141, 38, 90)
    P["buck.C"] = (141, 45, 90)

    # ---- 左边：XH 插座竖排，x = 7 ----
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
    lowside_left("FANE", 42, tach=True)       # 4 线风扇：D 是测速线的肖特基保护
    lowside_left("FANC", 56, tach=True)
    P["cam.J"] = (7, 68, 270)
    P["touch.J"] = (7, 78, 270)

    # ---- 中间：ESP32-S3 开发板插在两条 1×22 母座上，横放，天线（1 脚那头）朝左，USB 朝右 ----
    # 开发板正面朝上、天线朝上时 J1 在左边；转成天线朝左后 J1（JL）在下、J3（JR）在上，两排中心距 25.4mm
    P["mcu.JL"] = (70, 51.3, 0)
    P["mcu.JR"] = (70, 76.7, 0)

    # ---- 上边：传感器 / 屏幕插座，y = 92 ----
    # 顺序按它们接到的开发板引脚 / PCF8574 从左到右排，飞线不交叉（屏幕两个插座挨着，一根排线过去）
    order = ["disp.JA", "disp.JB", "co2.J", "i2c0.J", "wt.J", "i2c1.J1", "i2c1.J2", "leak.J", "low.J"]
    X = dict(zip(order, [17, 31, 45, 57.5, 70, 84, 98, 110, 121]))
    for key, x in X.items():
        P[key] = (x, 92, 180)
    P["disp.Rrst"] = (X["disp.JB"] - 2, 85.5, 90)
    P["disp.Crst"] = (X["disp.JB"] + 2, 85.5, 90)
    P["wt.R"] = (X["wt.J"], 86, 0)
    for g, j in (("i2c0", "i2c0.J"), ("i2c1", "i2c1.J1")):
        P[f"{g}.Rsda"] = (X[j] - 3, 86, 90)
        P[f"{g}.Rscl"] = (X[j], 86, 90)
        P[f"{g}.C"] = (X[j] + 4, 86, 90)
    P["leak.Rg"] = (X["leak.J"] - 5.5, 84, 90)
    P["leak.R"] = (X["leak.J"], 86, 0)
    P["leak.Q"] = (X["leak.J"] + 5.5, 84, 0)  # AO3401A：只在读数时给漏水模块供电
    P["low.R"] = (X["low.J"] + 1, 86, 0)

    # ---- 右边：PCF8574 ----
    P["pcf.U"] = (126, 66, 0)
    P["pcf.C"] = (126, 75, 0)

    # 按键插座（2026-12-11 加）：上边一排最右，上拉电阻在它下面
    P["btn.J"] = (134, 92, 180)
    for i, dx in ((1, -3), (2, 0), (3, 3)):
        P[f"btn.R{i}"] = (134 + dx, 86, 90)
    return P


# ======================================================================
#  大电流铜：先手画、锁定，再让自动布线绕开
#  PTC 约 4A（启动约 8A）、加热垫约 2.5A；自动布线会把地走成细线、用 0.3mm 过孔，扛不住
# ======================================================================

# 过孔尺寸（2026-12-17 人定加大）：下单选 2oz 铜，嘉立创 2oz 的焊环要 ≥ 0.254mm（jlcpcb.com/capabilities/pcb-capabilities）；
# EDA 规则里过孔孔径最小 0.3mm → 普通过孔 0.3 / 0.81（焊环 0.255），大电流过孔 0.45 / 1.0（焊环 0.275）
VIA_H, VIA_D = 0.30, 0.81
BIG_VIA_H, BIG_VIA_D = 0.45, 1.0
RING_MIN = 0.254


def power_copper(P) -> dict:
    """大电流铜，按 1oz 铜、温升 10°C 的线宽表（1A≈0.7mm，2A≈1.5mm，3A≈2.5mm）：
    - 12V 母线：顶层 + 底层各 3mm，沿板子下边连所有 12V 端子（PTC 约 4A + 加热垫约 2.5A 都从这里过）
    - PTC、加热垫的负载回路：MOS 散热焊盘 → 端子，3mm / 2.5mm 直线
    - 源极地：顶层宽铜 + 4 个 1.0mm 大过孔 → 底层 2.5mm 地线回 12V 输入端子
    - 5V 降压：开关环路（输入电容、1 脚、2 脚、续流二极管、电感、输出电容）全部手画
    """
    tracks, vias = [], []
    BUS_Y, BUS_W = 2.5, 2.5                         # 嘉立创默认规则线宽上限 100mil（2.54mm）：两层各 2.5mm 并联
    xs = sorted({P[k][0] - 2.5 for k in ("pump.JP", "LED.J", "AIR.J", "HEAT.J", "PTC.J", "in.J")})
    for layer in (1, 2):
        tracks.append({"net": "12V", "layer": layer, "w": BUS_W, "pts": [(x, BUS_Y) for x in xs]})
        for x in xs:
            tracks.append({"net": "12V", "layer": layer, "w": 2.0, "pts": [(x, BUS_Y), (x, 6)]})
    for name, w in (("PTC", 2.5), ("HEAT", 2.5), ("pump", 1.5)):
        q = P[f"{name}.Q"]
        jx = P[f"{name}.J" if name != "pump" else "pump.JP"][0] + 2.5
        tracks.append({"net": f"{name.upper()}_LS", "layer": 1, "w": w, "pts": [(jx, q[1] - 6.5), (jx, 6)]})
    # PTC 约 4A：顶层 2.5mm 之外，底层再并一条 2.5mm（散热焊盘里打 2 个过孔下去，端子是插件，两层相通）
    qx, qy, _ = P["PTC.Q"]
    px = qx + 1.2
    for dy in (-5.5, -4.0):
        vias.append({"net": "PTC_LS", "x": px, "y": qy + dy, "hole": BIG_VIA_H, "dia": BIG_VIA_D})
    tracks.append({"net": "PTC_LS", "layer": 2, "w": 2.5, "pts": [(px, qy - 4.0), (px, 9.0), (P["PTC.J"][0] + 2.5, 7.5), (P["PTC.J"][0] + 2.5, 6)]})
    for name in ("HEAT", "PTC"):
        x, y, _ = P[f"{name}.Q"]
        sx, sy = x - 2.27, y + 3.29                 # TO-252 转 270° 后源极（3 脚）的位置
        tracks.append({"net": "GND", "layer": 1, "w": 2.2, "pts": [(sx, sy), (sx - 4.1, sy)]})
        for dx in (-3.9, -2.4):
            for dy in (-0.7, 0.7):
                vias.append({"net": "GND", "x": round(sx + dx, 2), "y": round(sy + dy, 2), "hole": BIG_VIA_H, "dia": BIG_VIA_D})
    hx = P["HEAT.Q"][0] - 2.27 - 3.15
    gy = P["PTC.Q"][1] + 3.29
    jx = P["in.J"][0] + 2.5
    tracks.append({"net": "GND", "layer": 2, "w": 2.5, "pts": [(hx, gy), (jx - 7.5, gy), (jx, gy - 7.5), (jx, 6)]})

    # ---- 5V 降压（坐标跟着 layout() 里 buck.* 的位置算）----
    ux, uy, _ = P["buck.U"]
    pin = lambda k: (ux - 3.4 + 1.7 * (k - 1), uy - 4.95)          # 1–5 脚
    cin_p = (P["buck.Cin"][0], P["buck.Cin"][1] + 2.67)
    cin_n = (P["buck.Cin"][0], P["buck.Cin"][1] - 2.67)
    c2_p = (P["buck.Cin2"][0], P["buck.Cin2"][1] + 1.0)
    c2_n = (P["buck.Cin2"][0], P["buck.Cin2"][1] - 1.0)
    d_k = (P["buck.D"][0], P["buck.D"][1] + 2.2)
    d_a = (P["buck.D"][0], P["buck.D"][1] - 2.2)
    l1 = (P["buck.L"][0] - 2, P["buck.L"][1] - 5.18)
    l2 = (P["buck.L"][0], P["buck.L"][1] + 5.18)
    co_p = (P["buck.Co1"][0], P["buck.Co1"][1] - 2.67)
    y12 = pin(1)[1] - 0.85
    tracks.append({"net": "12V", "layer": 1, "w": 1.2, "pts": [cin_p, (cin_p[0], y12), (pin(1)[0], y12), pin(1)]})
    tracks.append({"net": "12V", "layer": 1, "w": 1.0, "pts": [c2_p, (c2_p[0], y12)]})
    ysw = pin(2)[1] - 2.85
    tracks.append({"net": "BUCK_SW", "layer": 1, "w": 1.2, "pts": [pin(2), (pin(2)[0], ysw), (d_k[0], ysw), d_k]})
    tracks.append({"net": "BUCK_SW", "layer": 1, "w": 1.5, "pts": [d_k, (l1[0] - 2.5, d_k[1]), (l1[0], l1[1] + 0.5)]})
    tracks.append({"net": "GND", "layer": 1, "w": 1.5, "pts": [(cin_n[0], d_a[1]), (c2_n[0], d_a[1]), d_a]})
    tracks.append({"net": "GND", "layer": 1, "w": 1.0, "pts": [c2_n, (c2_n[0], d_a[1])]})
    tracks.append({"net": "5V", "layer": 1, "w": 1.5, "pts": [(co_p[0], l2[1]), co_p]})
    for dx in (-2.0, 0.0, 2.0):                     # 散热焊盘（地）下面打过孔到底层地，帮芯片散热
        for dy in (1.5, 4.0):
            vias.append({"net": "GND", "x": ux + dx, "y": uy + dy, "hole": VIA_H, "dia": VIA_D})
    vias.append({"net": "GND", "x": d_a[0] + 2.2, "y": d_a[1], "hole": VIA_H, "dia": VIA_D})
    vias.append({"net": "GND", "x": cin_n[0] - 1.8, "y": d_a[1], "hole": VIA_H, "dia": VIA_D})
    return {"tracks": tracks, "vias": vias}


# ESP32-S3 开发板的 PCB 天线（1 脚那头，母座外面）：天线下面不铺铜、不走线（两层都禁）
def keepouts(P) -> list[tuple]:
    # 开发板（YD-ESP32-S3 / zave，人量 57.15×27.94mm）：商品图上 WROOM 模组的天线**伸出开发板 1 脚那头约 6.5mm**，
    # 天线下面整块都在开发板外面、离本板约 11mm 高。禁布区：从开发板板边往外 14mm（天线 6.5 + 余量），
    # 往里 0.5mm（再往里就是母座）；宽度两排母座各再往外 4mm（模组宽 18mm，比两排之间宽）。两层都不铺铜、不走线
    end = P["mcu.JL"][0] - 57.15 / 2               # 开发板 1 脚那头的板边
    return [(end - 14.0, P["mcu.JL"][1] - 4, end + 0.5, P["mcu.JR"][1] + 4)]


def stitching(placed, cu, keep) -> list[dict]:
    """沿板边一圈打地过孔（间距约 8mm），离器件、孔、手画铜、禁布区都留够距离"""
    out = []
    cands = []
    for x in range(10, 141, 8):
        cands += [(x + 0.0, 1.3), (x + 0.0, H - 1.3)]
    for y in range(12, 89, 8):
        cands += [(1.3, y + 0.0), (W - 1.3, y + 0.0)]
    for x, y in cands:
        ok = all(not (b[0] - 0.8 < x < b[2] + 0.8 and b[1] - 0.8 < y < b[3] + 0.8) for c in placed for b in c["cy"])
        ok &= all(math.dist((x, y), h) > 4.5 for h in HOLES)
        ok &= all(not (k[0] - 1 < x < k[2] + 1 and k[1] - 1 < y < k[3] + 1) for k in keep)
        ok &= all(_seg_rect_gap(a, b, (x, y, x, y)) > t["w"] / 2 + 0.4 + VIA_D / 2 for t in cu["tracks"] for a, b in zip(t["pts"], t["pts"][1:]))
        if ok:
            out.append({"net": "GND", "x": x, "y": y, "hole": VIA_H, "dia": VIA_D})
    return out


# 插座用途：印在底层丝印（底面没有器件，地方大），焊接和接线时翻过来看
LABELS = {
    "in.J": "12V IN", "PTC.J": "PTC", "HEAT.J": "HEAT PAD", "pump.JP": "PUMP",
    "pump.J": "PUMP SW/FLOAT", "LED.J": "LED", "AIR.J": "AIR", "VIB.J": "VIBRATE",
    "BUZ.J": "BUZZER", "FANE.J": "FAN EXH", "FANC.J": "FAN CIRC", "cam.J": "CAM 5V", "touch.J": "TOUCH",
    "disp.JA": "LCD A", "disp.JB": "LCD B", "co2.J": "CO2", "wt.J": "W.TEMP", "i2c0.J": "AHT IN",
    "i2c1.J1": "AHT OUT", "i2c1.J2": "SGP41", "low.J": "FLOAT LOW", "leak.J": "LEAK",
    "btn.J": "BUTTONS",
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
    out.append({"text": "AIPLANT CONTROL V3  2026-12", "x": 70, "y": 42, "rot": 0})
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
        if (v["dia"] - v["hole"]) / 2 < RING_MIN - 1e-9 or v["hole"] < 0.3 - 1e-9:
            errors.append(f"过孔 {v['x']},{v['y']} 孔 {v['hole']} / 焊盘 {v['dia']}：焊环 < {RING_MIN}mm 或孔 < 0.3mm（2oz 不够）")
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
            if p["n"] not in c["nets"]:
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
    big = {"12V", "PTC_LS", "HEAT_LS", "PUMP_LS", "BUCK_SW", "5V"}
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
            "keepouts": [[mil(k[0]), mil(k[1]), mil(k[2]), mil(k[3])] for k in keepouts(layout())],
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
    P = layout()
    cu = power_copper(P)
    keep = keepouts(P)
    cu["vias"] += stitching(placed, cu, keep)
    errors += check_copper(placed, cu)
    for k in keep:
        for c in placed:
            if any(_overlap(k, b) for b in c["cy"]):
                errors.append(f"{c['ref']} 在天线禁布区里")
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
