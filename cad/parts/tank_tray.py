"""水箱底托（3D 打印 PETG，1 个）：U 形薄板，围着加热垫的前边和左右两边，把桶底悬空的部分垫到和加热垫一样高；
外边缘带限位矮墙（替代原来的两段硅胶限位条），桶底后角有挡块（推到底就停，不会压到后面的 KSD301 / 保险丝）；
前左角开一个窗口放漏水探头板（齿面朝上，躺在底板上，桶底盖在它上面挡住凝结水）。

运行：.venv/Scripts/python.exe cad/parts/tank_tray.py
输出：cad/out/tank_tray/tray.stl、info.json

为什么要它（2026-12-19 人发现）：桶底 171×171（上大下小），加热垫 150×150 往后挪了 35，
桶底前面约 45mm、左右各约 10mm 落在密度板上，后面落在 2.1mm 厚的加热垫上 → 桶底被加热垫前边顶弯、桶往前斜。
为什么只垫一圈、不打整块：整块垫在桶和加热垫之间会挡热；垫在加热垫底下也没必要（往下只散约 2W）。

坐标：展示盒坐标（x 0 = 左边亚克力外面，y 0 = 前面，z 0 = 底板上表面），和 cad/layout.py 一样，装配时不用换算。
加热垫的实际位置决定底托的位置：底托内边离加热垫 CLR_PAD，套在加热垫外面自己就对正了。
打印：底面贴床，不要支撑；薄的大平板，PETG 抹胶或用纹理板，加 5mm 裙边（brim）防翘。
"""
from __future__ import annotations

from print_common import P, blk, export

TA = P["acrylic_t"]
W = P["box"]["inner_w"] + 2 * TA
D = P["box"]["inner_d"] + 2 * TA
CX, CY = W / 2, D / 2
BOT = P["reservoir"]["bottom_w"]                    # 桶底 171（人量）
PAD = P["heat_stack"]["pad"]                        # 加热垫厚 2.1（人量 2026-12-19）
PAD_W = 150.0
PAD_Y0 = CY - 75 + P["heat_stack"]["pad_shift_back"]

CLR_PAD = 1.0        # 底托内边离加热垫
CLR_TANK = 1.0       # 限位墙离桶底
WALL_T = 2.4
WALL_H = 4.0         # 限位墙高出底托上表面（= 桶底）
STOP_D = 4.0         # 后角挡块前后长

LEAK = dict(w=54.0, d=40.0, clr=1.0, x_out=4.0)     # 探头板（常见 54×40，照片量约 52×37）；带针脚的那条短边伸出桶底 x_out
TUNNEL, TUNNEL_H = 14.0, 4.0                          # 左墙底下的隧道（宽、高）：上面 2.1 厚的墙顶照样挡桶，打印时 14mm 搭桥不用支撑


def geom() -> dict:
    tx0, tx1, ty0, ty1 = CX - BOT / 2, CX + BOT / 2, CY - BOT / 2, CY + BOT / 2
    px0, px1, py0 = CX - PAD_W / 2, CX + PAD_W / 2, PAD_Y0
    lx0 = tx0 - LEAK["x_out"]                                    # 针脚那头伸出桶底，针脚上的黑色塑料座不被桶底压住
    ly1 = py0 - CLR_PAD - LEAK["clr"]                            # 窗口后边和加热垫缺口连通，前面留一条横梁
    return dict(t=(tx0, tx1, ty0, ty1), p=(px0, px1, py0), leak=(lx0, lx0 + LEAK["w"], ly1 - LEAK["d"], ly1))


def tray():
    g = geom()
    tx0, tx1, ty0, ty1 = g["t"]
    px0, px1, py0 = g["p"]
    lx0, lx1, ly0, ly1 = g["leak"]
    c = LEAK["clr"]
    wx0 = min(tx0 - CLR_TANK - WALL_T, lx0 - c - WALL_T)        # 左墙外边让出探头板伸出来的那一截
    wx1 = tx1 + CLR_TANK + WALL_T
    top = PAD + WALL_H
    b = blk(wx0, wx1, ty0, ty1 + STOP_D, 0, PAD)
    b = b.cut(blk(px0 - CLR_PAD, px1 + CLR_PAD, py0 - CLR_PAD, ty1 + STOP_D + 1, -1, PAD + 1))     # 加热垫
    for x0, x1 in ((wx0, tx0 - CLR_TANK), (tx1 + CLR_TANK, wx1)):                                    # 左右限位墙
        b = b.union(blk(x0, x1, ty0, ty1 + STOP_D, 0, top))
    for x0, x1 in ((wx0, px0 - CLR_PAD), (px1 + CLR_PAD, wx1)):                                       # 后角挡块
        b = b.union(blk(x0, x1, ty1 + CLR_TANK, ty1 + CLR_TANK + STOP_D - 1, 0, top))
    b = b.cut(blk(lx0 - c, lx1 + c, ly0 - c, ly1 + c, -1, top + 1))                                  # 探头窗口
    yc = (ly0 + ly1) / 2
    b = b.cut(blk(wx0 - 1, lx0 - c + 0.5, yc - TUNNEL / 2, yc + TUNNEL / 2, -1, TUNNEL_H))          # 墙下隧道：针脚 + 杜邦线出去，地上的水流进来
    return b


def main() -> None:
    g = geom()
    px0, px1, py0 = g["p"]
    lx0, lx1, ly0, ly1 = g["leak"]
    t = tray()
    pad = blk(px0, px1, py0, py0 + PAD_W, 0, PAD)
    tank = blk(*g["t"], PAD, PAD + 30)
    leak = blk(lx0, lx1, ly0, ly1, 0, 1.6)
    info = export("tank_tray", {"tray": t}, dummies={"加热垫": pad, "桶底": tank, "漏水探头板": leak},
                  extra={"打印": "1 个，PETG，底面贴床，不要支撑，加 5mm 裙边防翘",
                         "探头板上表面离桶底": f"{PAD - 1.6:.1f} mm（板厚按 1.6）"})
    bb = info["文件"]["tray"]["外形 mm"]
    assert bb[0] <= 250 and bb[1] <= 250, "放不上拓竹 A1 的 256 打印板"


if __name__ == "__main__":
    main()
