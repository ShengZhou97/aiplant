"""竖线槽（3D 打印 PETG，和番茄巴士同色）：从巴士车尾接住线束，沿展示盒右侧板外竖直上去，翻过顶板边进后右角穿线孔。

运行：.venv/Scripts/python.exe cad/parts/cable_trough.py → cad/out/cable_trough/*.stl
用世界坐标（和 cad/layout.py 一样，x 0 = 亚克力左外边，右侧板外面 x = 255）。
- 竖直 U 槽：底板贴右侧板（VHB），两边侧壁，开口朝外（右），盖板卡上去。分 3 段，每段单独贴，对齐叠起来。
  侧壁外面有一条浅槽，盖板两边的小钩卡进去。先打 test_* 20mm 试件，试卡扣松紧再打整段。
- 第 1 段前壁开两个窗：z 78–124 接巴士车尾的线缆出口，z 25–55 进水管（巴士站在 10mm 肉垫脚上，都按抬高后的位置）。
  第 1 段盖板下部开一个缺口：蠕动泵两个管口朝竖线槽，伸进缺口，管子直接进槽（2026-12-18）。
- 弯头：罩住顶板边，往里盖到后右角 Ø35 穿线孔上面；底边贴 VHB 在顶板上面。线在弯头里从穿线孔（不装孔盖，直接通孔）下到箱子里，顶上看不到散线。
  弯头前壁开一个 Ø7 小口，摄像头（小鸟）的电源线从这里出来，沿顶板走到小鸟。
- 站牌（2026-12-18 人要“车站”样子）：竖线槽 = 站牌杆，顶上朝前挂一块“番茄站”站牌，在巴士后上方，正面看得见。
  背面一块 1.8mm 垫块 VHB 贴在线槽前壁上（不碰盖板，盖板照样能拆）。凹字，正面朝下打印。
打印：直段竖放（底板贴床也可以，侧壁直立）；盖板平放；弯头倒放（顶面贴床）。
"""
from __future__ import annotations

import cadquery as cq

from print_common import P, blk, export

T = P["prints"]["cable_trough"]
CC = P["cable_channel"]
W, TA = 255.0, P["acrylic_t"]
Y0 = P["control_box"]["d"] + 3
WL = CC["wall"]
X_BASE1 = W + WL                         # 底板外面 = 右侧板
X_OPEN = X_BASE1 + CC["inner_x"] + WL    # 开口面（= 盖板里面）
Y1 = Y0 + CC["inner_y"] + 2 * WL
CT = T["cover_t"]
X_CV = X_OPEN + CT                       # 盖板外面
Z_BOARD = P["box"]["inner_h"] + P["wood_t"]           # 顶板下面 = 612
H = Z_BOARD + P["wood_t"]                              # 顶板上面 = 624
GX = GY = -5 + 265 - 27.5                              # 穿线孔中心（顶板后右角）
SN = T["snap"]                          # 卡扣（2026-12-22 改了 3 次，见 params prints.cable_trough.snap.note）
# 槽和钩的“深度”（离开口面多远）在打印时是 z 方向（层高 0.2）：都取 0.2 的整数倍，挡面间隙 ≥ 2 层
GROOVE = (X_OPEN - SN["groove_x"] - SN["groove_w"], X_OPEN - SN["groove_x"])
BEAD = SN["bead_t"]                     # 槽那一圈的侧壁往里加厚（槽挖深了侧壁还剩够厚）
TOP_EDGE = W + P["box"]["top_overhang_right"]          # 顶板右边（人实测比亚克力右外面多 4.4–4.5）


def tri(pts, z0, z1) -> cq.Workplane:
    """xy 平面里的多边形，沿 z 拉伸 z0–z1。"""
    return cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0).translate((0, 0, z0))


def flip_y(pts):
    return [(x, Y0 + Y1 - y) for x, y in pts]


def u(z0, z1, windows=()) -> cq.Workplane:
    s = blk(W, X_BASE1, Y0, Y1, z0, z1).union(blk(W, X_OPEN, Y0, Y0 + WL, z0, z1)).union(blk(W, X_OPEN, Y1 - WL, Y1, z0, z1))
    b0, b1 = GROOVE[0] - 1.0, GROOVE[1] + 1.0                   # 加厚条：比槽上下各宽 1，下面 45° 斜（竖放打印不用支撑）
    bead = [(b1, Y0 + WL - 0.1), (b1, Y0 + WL + BEAD), (b0 + BEAD, Y0 + WL + BEAD), (b0, Y0 + WL - 0.1)]
    s = s.union(tri(bead, z0, z1)).union(tri(flip_y(bead), z0, z1))
    s = s.cut(blk(*GROOVE, Y0 - 0.1, Y0 + SN["groove_d"], z0 - 1, z1 + 1)).cut(blk(*GROOVE, Y1 - SN["groove_d"], Y1 + 0.1, z0 - 1, z1 + 1))
    c = SN["edge_chamfer"]                               # 开口边外角倒角：盖板唇边好对上
    ch = [(X_OPEN - c - 0.1, Y0 - 0.1), (X_OPEN + 0.1, Y0 - 0.1), (X_OPEN + 0.1, Y0 + c + 0.1)]
    s = s.cut(tri(ch, z0 - 1, z1 + 1)).cut(tri(flip_y(ch), z0 - 1, z1 + 1))
    for wz0, wz1 in windows:
        s = s.cut(blk(X_BASE1 + 2, X_OPEN + 0.1, Y0 - 0.1, Y0 + WL + BEAD + 0.1, wz0, wz1))
    return s


def cover(z0, z1, notches=()) -> cq.Workplane:
    c = blk(X_OPEN, X_CV, Y0 - 1.8, Y1 + 1.8, z0, z1)
    g, h = SN["lip_gap"], SN["hook"]
    xr = X_OPEN - SN["hook_x"]                            # 钩子挡面（往外拉时顶住槽的外边，方的；比槽外边深 hook_x − groove_x）
    xa = xr - SN["hook_w"]                                # 钩子根部前边（唇边面上）
    hook = [(xa - 0.2, Y0 - g - 0.2), (xr, Y0 - g - 0.2), (xr, Y0 + h), (xa + g + h, Y0 + h)]   # 45° 斜导入，朝唇边尖
    for ya, yb, pts in ((Y0 - 1.8, Y0 - g, hook), (Y1 + g, Y1 + 1.8, flip_y(hook))):
        c = c.union(blk(X_OPEN - SN["lip_len"], X_OPEN + 0.1, ya, yb, z0, z1))             # 包住侧壁的唇边
        c = c.union(tri(pts, z0, z1))                                                       # 小钩
    for n in notches:                                   # (z0, z1) 或 (z0, z1, y1)：从前边切到 y1
        nz0, nz1 = n[0], n[1]
        c = c.cut(blk(X_OPEN - SN["lip_len"] - 0.5, X_CV + 1, Y0 - 3, n[2] if len(n) > 2 else Y0 + 3.5, nz0, nz1))
    return c


def elbow() -> cq.Workplane:
    XE = GX - 20.5                       # 弯头里端（盖过穿线孔）
    YB = GY + 20.5                       # 弯头后边（盖过穿线孔后沿）
    XB = TOP_EDGE + 0.5                  # 弯头下部里面，离顶板右边 0.5
    e = blk(XB, X_CV, Y0, Y0 + WL, Z_BOARD, H + 0.5).union(blk(XB, X_CV, Y1 - WL, Y1, Z_BOARD, H + 0.5))
    e = e.union(blk(X_OPEN, X_CV, Y0, Y1, Z_BOARD, H + 0.5)).union(blk(XB, X_CV, Y1 - 0.5, YB, H - 1.5, H + 0.5))
    top_h = CC["inner_x"]
    e = e.union(blk(XE, X_CV, Y0, Y0 + WL, H, H + top_h)).union(blk(XE, X_CV, YB - WL, YB, H, H + top_h))
    e = e.union(blk(XE, XE + WL, Y0, YB, H, H + top_h)).union(blk(X_OPEN, X_CV, Y0, YB, H, H + top_h))
    e = e.union(blk(XE, X_CV, Y0, YB, H + top_h, H + top_h + WL))
    return e.cut(cq.Workplane("XZ", origin=(X_OPEN - 8, Y0 + WL + 1, H + top_h / 2)).circle(3.5).extrude(WL + 2))   # 摄像头线出口


def stop_sign() -> cq.Workplane:
    S = T["stop_sign"]
    yb = Y0 - 1.1                        # 垫块背面（VHB 1.1mm 贴线槽前壁 y = Y0）
    y_pl = yb - S["pad_t"]               # 站牌背面
    yf = y_pl - S["t"]                   # 站牌正面（朝用户）
    x0, z0 = W + 0.5, S["z0"]
    x1, z1 = x0 + S["w"], z0 + S["h"]
    plate = blk(x0, x1, yf, y_pl, z0, z1).edges("|Y").fillet(7)
    plate = plate.union(blk(W + 1, X_OPEN - 5, y_pl - 0.5, yb, z0 + 4, z1 - 4))          # 垫块
    ring = blk(x0 + 2.5, x1 - 2.5, yf - 1, yf + 0.6, z0 + 2.5, z1 - 2.5).edges("|Y").fillet(5)
    ring = ring.cut(blk(x0 + 4, x1 - 4, yf - 2, yf + 1, z0 + 4, z1 - 4).edges("|Y").fillet(3.5))
    plate = plate.cut(ring)                                                               # 一圈凹边框
    cx = (x0 + x1) / 2
    try:
        for txt, size, zc in (("番茄站", 13.0, z0 + S["h"] * 0.62), ("TOMATO STOP", 5.0, z0 + S["h"] * 0.27)):
            t = cq.Workplane("XZ", origin=(cx, yf + 0.8, zc)).text(txt, size, 0.8, fontPath="C:/Windows/Fonts/simhei.ttf", halign="center", valign="center")
            plate = plate.cut(t)
    except Exception as e:                                                               # 没有字体就只留边框
        print("站牌字跳过：", e)
    return plate


def main() -> None:
    seg = T["seg_max"]
    cuts = [0.0, Z_BOARD / 3, 2 * Z_BOARD / 3, Z_BOARD]
    assert max(b - a for a, b in zip(cuts, cuts[1:])) <= seg, "分段太长，打印床放不下"
    ph = P["control_box"]["paw_h"]                       # 巴士站在肉垫脚上，出口跟着抬高
    win = [(68 + ph, 114 + ph), (15 + ph, 45 + ph)]       # 2026-12-18 线缆窗跟巴士出口一起改高：z 68–114（巴士坐标）
    # 2026-12-18：蠕动泵管口朝竖线槽（泵头摆正、两孔上下，photo/蠕动泵水管横着安装孔竖着），管口伸进第 1 段盖板的缺口，
    # 两根管直接进槽：一根往上去水箱，一根从槽底下去桌边水瓶。缺口按照片量的管口高度（电机轴 z 34 ± 12.6）各放宽 5，后边留一条连着
    global PUMP_NOTCH
    PUMP_NOTCH = (34 - 12.6 - 5 + ph, 34 + 12.6 + 5 + ph, P["control_box"]["d"] + 40)
    pieces = {}
    for i in range(3):
        z0, z1 = cuts[i], cuts[i + 1]
        w = [(a, b) for a, b in win if z0 < a < z1]
        pieces[f"seg{i + 1}"] = u(z0, z1 - 0.3, w)
        pieces[f"cover{i + 1}"] = cover(z0, z1 - 0.3, [win[0], PUMP_NOTCH] if i == 0 else [])
    pieces["elbow"] = elbow()
    pieces["stop_sign"] = stop_sign()
    pieces["test_seg"] = u(0, T["test_len"]).translate((0, 0, -100))
    pieces["test_cover"] = cover(0, T["test_len"]).translate((0, 0, -100))
    dummies = {"右侧板": blk(W - TA, W, 0, 255, 12, Z_BOARD),
               "顶板": blk(-5, TOP_EDGE, -5, 260, Z_BOARD, H).cut(cq.Workplane().center(GX, GY).circle(17.5).extrude(30).translate((0, 0, Z_BOARD - 5))),
               "巴士线缆出口": blk(267, 295, 200, 206, 68 + ph, 114 + ph)}
    info = export("cable_trough", pieces, dummies,
                  {"装法": "先打 test_seg + test_cover 试卡扣 → 第 1 段对准巴士车尾出口贴右侧板（VHB）→ 第 2、3 段对齐叠上去贴 → 放线 → 卡盖板 → 弯头罩住顶板边和穿线孔，底边 VHB 贴顶板",
                   "分段高度 mm": [round(b - a, 1) for a, b in zip(cuts, cuts[1:])]})
    for i in range(1, 4):
        a, c = pieces[f"seg{i}"], pieces[f"cover{i}"]
        if a.intersect(c).vals() and abs(a.intersect(c).val().Volume()) > 0.5:
            print(f"❌ seg{i} 和 cover{i} 重叠")


if __name__ == "__main__":
    main()
