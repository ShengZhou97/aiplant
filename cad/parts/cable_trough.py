"""竖线槽（3D 打印 PETG，和番茄巴士同色）：从巴士车尾接住线束，沿展示盒右侧板外竖直上去，翻过顶板边进后右角穿线孔。

运行：.venv/Scripts/python.exe cad/parts/cable_trough.py → cad/out/cable_trough/*.stl
用世界坐标（和 cad/layout.py 一样，x 0 = 亚克力左外边，右侧板外面 x = 255）。
- 竖直 U 槽：底板贴右侧板（VHB），两边侧壁，开口朝外（右），盖板卡上去。分 3 段，每段单独贴，对齐叠起来。
  侧壁外面有一条浅槽，盖板两边的小钩卡进去。先打 test_* 20mm 试件，试卡扣松紧再打整段。
- 第 1 段前壁开两个窗：z 85–117 接巴士车尾的线缆出口，z 15–45 进水管。
- 弯头：罩住顶板边，往里盖到后右角 Ø35 穿线孔上面；底边贴 VHB 在顶板上面。线在弯头里从穿线孔下到箱子里，顶上看不到散线。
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
GROOVE = (X_OPEN - 4, X_OPEN - 3)


def u(z0, z1, windows=()) -> cq.Workplane:
    s = blk(W, X_BASE1, Y0, Y1, z0, z1).union(blk(W, X_OPEN, Y0, Y0 + WL, z0, z1)).union(blk(W, X_OPEN, Y1 - WL, Y1, z0, z1))
    s = s.cut(blk(*GROOVE, Y0 - 0.1, Y0 + 0.5, z0 - 1, z1 + 1)).cut(blk(*GROOVE, Y1 - 0.5, Y1 + 0.1, z0 - 1, z1 + 1))
    for wz0, wz1 in windows:
        s = s.cut(blk(X_BASE1 + 2, X_OPEN + 0.1, Y0 - 0.1, Y0 + WL + 0.1, wz0, wz1))
    return s


def cover(z0, z1, notches=()) -> cq.Workplane:
    c = blk(X_OPEN, X_CV, Y0 - 1.8, Y1 + 1.8, z0, z1)
    for ya, yb, hy0, hy1 in ((Y0 - 1.8, Y0 - 0.2, Y0 - 0.2, Y0 + 0.4), (Y1 + 0.2, Y1 + 1.8, Y1 - 0.4, Y1 + 0.2)):
        c = c.union(blk(X_OPEN - 4.5, X_OPEN + 0.1, ya, yb, z0, z1))                       # 包住侧壁的唇边
        c = c.union(blk(GROOVE[0] + 0.15, GROOVE[1] - 0.15, hy0, hy1, z0, z1))            # 小钩
    for nz0, nz1 in notches:
        c = c.cut(blk(X_OPEN - 5, X_CV + 1, Y0 - 3, Y0 + 3.5, nz0, nz1))
    return c


def elbow() -> cq.Workplane:
    XE = GX - 20.5                       # 弯头里端（盖过穿线孔）
    YB = GY + 20.5                       # 弯头后边（盖过穿线孔后沿）
    e = blk(260, X_CV, Y0, Y0 + WL, Z_BOARD, H + 0.5).union(blk(260, X_CV, Y1 - WL, Y1, Z_BOARD, H + 0.5))
    e = e.union(blk(X_OPEN, X_CV, Y0, Y1, Z_BOARD, H + 0.5)).union(blk(260, X_CV, Y1 - 0.5, YB, H - 1.5, H + 0.5))
    top_h = CC["inner_x"]
    e = e.union(blk(XE, X_CV, Y0, Y0 + WL, H, H + top_h)).union(blk(XE, X_CV, YB - WL, YB, H, H + top_h))
    e = e.union(blk(XE, XE + WL, Y0, YB, H, H + top_h)).union(blk(X_OPEN, X_CV, Y0, YB, H, H + top_h))
    return e.union(blk(XE, X_CV, Y0, YB, H + top_h, H + top_h + WL))


def main() -> None:
    seg = T["seg_max"]
    cuts = [0.0, Z_BOARD / 3, 2 * Z_BOARD / 3, Z_BOARD]
    assert max(b - a for a, b in zip(cuts, cuts[1:])) <= seg, "分段太长，打印床放不下"
    win = [(85, 117), (15, 45)]
    pieces = {}
    for i in range(3):
        z0, z1 = cuts[i], cuts[i + 1]
        w = [(a, b) for a, b in win if z0 < a < z1]
        pieces[f"seg{i + 1}"] = u(z0, z1 - 0.3, w)
        pieces[f"cover{i + 1}"] = cover(z0, z1 - 0.3, [(85, 117)] if i == 0 else [])
    pieces["elbow"] = elbow()
    pieces["test_seg"] = u(0, T["test_len"]).translate((0, 0, -100))
    pieces["test_cover"] = cover(0, T["test_len"]).translate((0, 0, -100))
    dummies = {"右侧板": blk(W - TA, W, 0, 255, 12, Z_BOARD),
               "顶板": blk(-5, 260, -5, 260, Z_BOARD, H).cut(cq.Workplane().center(GX, GY).circle(17.5).extrude(30).translate((0, 0, Z_BOARD - 5))),
               "巴士线缆出口": blk(267, 295, 200, 206, 91, 111)}
    info = export("cable_trough", pieces, dummies,
                  {"装法": "先打 test_seg + test_cover 试卡扣 → 第 1 段对准巴士车尾出口贴右侧板（VHB）→ 第 2、3 段对齐叠上去贴 → 放线 → 卡盖板 → 弯头罩住顶板边和穿线孔，底边 VHB 贴顶板",
                   "分段高度 mm": [round(b - a, 1) for a, b in zip(cuts, cuts[1:])]})
    for i in range(1, 4):
        a, c = pieces[f"seg{i}"], pieces[f"cover{i}"]
        if a.intersect(c).vals() and abs(a.intersect(c).val().Volume()) > 0.5:
            print(f"❌ seg{i} 和 cover{i} 重叠")


if __name__ == "__main__":
    main()
