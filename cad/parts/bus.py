"""控制盒 · 番茄巴士（3D 打印外壳）。设计思路见 docs/enclosure-concept.md，草图 docs/enclosure-bus-sketch.png。

运行：.venv/Scripts/python.exe cad/parts/bus.py
输出：cad/out/bus/*.stl（每个打印件一个）、bus.step（装配，含内部零件的占位块）、info.json（尺寸和碰撞检查）

坐标（和 cad/layout.py 的控制盒一致）：
  x 0 → 120：0 = 巴士左侧（贴展示盒那侧），120 = 右侧（外侧，有车门和方向开关）
  y 0 → 200：0 = 车头（挡风玻璃 = 屏幕，朝用户），200 = 车尾（品字插座、油箱盖、线缆出口）
  z 0 → 150：0 = 车底板下表面；肉垫脚另算，在 z < 0
单位 mm。外形尺寸读 cad/params.json 的 control_box。

打印件（都建议 PETG；电源隔仓贴着 220V，车身最好用阻燃料，见 info.json 的说明）：
  body      车身（车底 + 四壁 + 电源隔仓墙），开口朝上直立打印，不用支撑（窗格是贯通槽）
  roof      可拆车顶（带插进车身的止口），顶面朝下打印
  bay_lid   电源隔仓盖（M3 自攻螺丝 ×3）
  ear       猫耳 ×2（粘在车顶，插销定位）
  calyx     番茄蒂（绿色，粘在车顶中间）
  paw       肉垫脚 ×4（深色，插进车底的孔）
  tail      尾巴 = 提手（两根插销插进车尾，侧躺打印加少量支撑）
  carrier   控制板托板：控制板先在桌上拧在托板上、接好所有线，再整块从上面插进左壁的两条滑轨
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
P = json.loads((ROOT / "cad/params.json").read_text(encoding="utf-8"))
CB = P["control_box"]
OUT = ROOT / "cad/out/bus"

W, D, H = CB["w"], CB["d"], CB["h"]      # 120 × 200 × 150
T = 2.5                                  # 壁厚
R_V, R_TOP, R_BOT = 12.0, 30.0, 4.0      # 竖边、顶边、底边圆角（顶边 R30 = 面包形圆顶，不那么方）
SPLIT = 117.0                            # 车身 / 车顶分界（车顶可拆，在顶边圆角开始的地方 z = H - R_TOP 下面一点）
PIN_CLR = 0.5                            # 插销孔比插销大多少（直径）。2026-12-21 改：人自己用拓竹 FDM 打红色 PETG，FDM 的孔会缩小约 0.2，原来按 MJF 留的 0.2–0.3 插不进
LIP_H, LIP_T, CLR = 3.0, 2.0, 0.4        # 车顶止口：高、厚、间隙（2026-12-18 0.3 → 0.4：送嘉立创 MJF 尼龙，规范装配间隙 0.2–0.4、200mm 件公差 ±0.4%）

# ---------- 屏幕 GMT024（library/modules/display/gmt024-st7789.yaml；规格书第 4 页）----------
MOD_L, MOD_W = 70.30, 42.72              # 模块电路板 长 × 宽（横装：长沿 x，宽沿 z）
VA_L, VA_W = 49.66, 37.42                # 可视区
VA_FROM_HDR = 7.29                       # 可视区离排针那头的距离（4.64 + 2.65）
GLASS_TO_PCB = 2.20                      # 玻璃前表面到电路板前表面
HOLE_IN = 2.5                            # 安装孔中心离板边
SCR_Z0 = 58.0                            # 模块下边离车底
va_c_from_left = MOD_L - (VA_FROM_HDR + VA_L / 2)          # 排针在右（+x）那头
SCR_X0 = W / 2 - va_c_from_left                            # 让可视区左右居中
SCR_ZC = SCR_Z0 + MOD_W / 2

BTN_D, BTN_Z = 11.55 + 0.5, 45.0         # 12mm 按键：螺纹外径 11.55（2026-12-21 人实测）+ FDM 间隙 0.5
BTN_X = {"翻页（左车灯）": 22.0, "按住说话（喇叭）": 60.0, "静音（右车灯）": 98.0}
MOUTH_ZC = 20.0                          # 车头格栅中心高度
SIGN = (36.0, 84.0, 103.0, 115.0)        # 路牌 x0, x1, z0, z1

# ---------- 内部零件（和 hardware/bom.yaml 一致）----------
PCB = dict(y0=24.0, z0=30.0, L=150.0, Hh=100.0, t=1.6, comp=22.0)                  # 控制板，贴左壁（元件朝车里）
CAR = dict(x0=3.0, t=2.0, y0=19.0, y1=179.0, z0=28.2, z1=129.5, standoff=3.5)      # 托板：x 3–5，控制板背面在 x = 8.5
PCB_HOLES = [(4, 4), (146, 4), (4, 96), (146, 96)]                                # hardware/circuit/pcb.py
PSU = dict(x0=83.75, y0=28.0, z0=12.5, w=30.0, d=129.0, h=97.0)                     # LRS-100-12 竖立
BAY = dict(x_wall=78.0, y_wall=25.0, top=113.0, wall=2.0)                          # 电源隔仓（车尾右侧）
IEC = dict(xc=98.75, zc=84.0, w=27.5 + 0.5, h=47.4 + 0.5, depth=30.0)              # 品字插座开孔：本体 27.5×47.4（2026-12-21 人实测，两长边弹簧卡扣凸出 2.3）+ FDM 间隙 0.5
# 2026-12-19 xc 94 → 98.75（隔仓里左右居中，两边各空 4.65）：挖孔审计发现开孔左边贴着隔仓墙（x 79.9，墙到 x 80）；
# 商品图（docs/purchase/datasheet/品字插座.jpg）卡扣在两条长边上，贴着墙的那个卡扣弹不开、卡不住
# 蠕动泵 293KC/ZL（photo/蠕动泵）：2026-12-18 人定“电机在车里、泵头在车外”——看得见水，漏水也不进电路。
# 电机 Ø31 × 45、安装板两耳孔距 50、孔 Ø3.5（人实测）。
# 2026-12-18 人拍正面照（photo/蠕动泵水管横着安装孔竖着）：泵头摆正时两孔上下一条竖线（ear_deg 90），两个管口在泵头一侧横着出来。
# AI 按照片量（没放尺子，用孔距 50 当比例尺，泵头面比安装板离镜头近，±2–3mm）：泵壳圆 Ø33，管口伸到离电机轴 26.5；安装板宽约 31、
# 连耳朵高约 58；泵头厚 36 仍按商品页估。管口朝 −x（朝竖线槽，从车尾后面看是朝右），伸进竖线槽盖板的缺口，管子直接进槽。
# 不朝 +x：那样水管口跑到 220V 电源隔仓那一边（tests/test_mains_isolation.py 要求水在左、220V 在右）。
# 中心抬到 zc 34：下孔螺母离车底板够远，上孔螺母让开尾巴插销座。
PERI = dict(xc=60.0, zc=34.0, motor_d=31.0, motor_l=45.0, term=6.0, hole_pitch=50.0, hole_d=3.5, ear_deg=90.0,
            head_x0=-26.5, head_x1=16.5, head_h=33.0, head_d=36.0, plate_w=31.0, plate_h=58.0, plate_t=3.0, wall_hole=34.0)
AIRP = dict(x0=33.0, y0=24.0, z0=T, w=37.0, d=75.0, h=55.0)                        # 气泵 75×55×37（侧放；2026-12-18 人实测，photo/气泵）
# 2026-12-18 人拍照（photo/蜂鸣器、ANT30模块、GY-SGP41模块），AI 按照片里的尺子量（±0.5）
BUZ = dict(board_l=33.2, board_w=13.1, board_t=1.6, d=12.0, h=10.0)              # 蜂鸣器模块 MH-FMG：蜂鸣器在板子一头；高 10（2026-12-18 人实测）
SENS = {"AHT30": (10.2, 15.7), "SGP41": (11.0, 12.7)}                           # 模块 宽 × 高（立着插进小隔间的槽里，排针朝上）
SENS_SLOT = dict(y0=6.0, w=2.1, z0=T, z_seat=8.0, x=(67.4, 79.4))                  # 槽：前后两条筋夹出 2.1 宽的缝（板厚 1.6；2026-12-18 1.9 → 2.1：MJF 孔和缝会缩小、公差 ±0.3），模块底边坐在 z_seat
CABLE = dict(xc=26.0, zc=91.0, w=28.0, h=46.0)    # 线缆出口（2026-12-18 20 高 → 46 高：16 根线和管约 472mm²，原来 28×20 只有约 505mm²、占 93%；
                                                  # 和竖线槽窗口 x 4–34 对上的宽度只有 22，改高后对上面积约 985mm²，占 48% ≤ 50%）
SW = dict(y=18.0, z=75.0, d=6.3, body=(24.0, 13.0, 12.0), nut=2.0, pins=6.0)   # 方向开关：M6 螺纹 + 内外螺母夹住；本体 24×13×12（不算引脚，2026-12-18 人实测），长边竖着
WINDOWS = [(48, 78), (86, 116), (124, 154), (162, 190)]   # 侧窗 y 范围
WIN_Z = (82.0, 114.0)
TAIL_Z = (70.0, 108.0)                   # 尾巴两根插销的高度
PAWS = [(17, 30), (103, 30), (17, 170), (103, 170)]


# ================= 小工具 =================
def blk(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def rbox(x0, y0, z0, w, d, h, rv, rt=0.0):
    s = cq.Workplane("XY").box(w, d, h, centered=False).edges("|Z").fillet(rv)
    if rt > 0:
        s = s.faces(">Z").edges().fillet(rt)
    return s.translate((x0, y0, z0))


def rrect_z(xc, yc, z0, w, d, h, r):
    """水平圆角矩形柱（轴向 z）。"""
    return cq.Workplane("XY").rect(w, d).extrude(h).edges("|Z").fillet(r).translate((xc, yc, z0))


def rrect_y(xc, zc, y0, w, h, depth, r):
    """竖直面上的圆角矩形柱（轴向 y，从 y0 往 +y 长 depth）。"""
    s = cq.Workplane("XY").rect(w, h).extrude(depth).edges("|Z").fillet(r) if r > 0 else cq.Workplane("XY").rect(w, h).extrude(depth)
    return s.rotate((0, 0, 0), (1, 0, 0), -90).translate((xc, y0, zc))


def rrect_x(yc, zc, x0, d, h, depth, r):
    """侧面上的圆角矩形柱（轴向 x，从 x0 往 +x 长 depth）。"""
    s = cq.Workplane("XY").rect(d, h).extrude(depth)
    if r > 0:
        s = s.edges("|Z").fillet(r)
    return s.rotate((0, 0, 0), (0, 1, 0), 90).rotate((0, 0, 0), (1, 0, 0), 90).translate((x0, yc, zc))


def cyl_y(xc, zc, y0, dia, length):
    return cq.Workplane("XZ").circle(dia / 2).extrude(-length).translate((xc, y0, zc))


def cyl_x(yc, zc, x0, dia, length):
    return cq.Workplane("YZ").circle(dia / 2).extrude(length).translate((x0, yc, zc))


def cyl_z(xc, yc, z0, dia, length):
    return cq.Workplane("XY").circle(dia / 2).extrude(length).translate((xc, yc, z0))


# ================= 车身外壳 =================
def shell():
    outer = rbox(0, 0, 0, W, D, H, R_V, R_TOP)
    outer = outer.faces("<Z").edges().fillet(R_BOT)
    inner = rbox(T, T, T, W - 2 * T, D - 2 * T, H - 2 * T, R_V - T, R_TOP - T)
    return outer.cut(inner)


def front_features(b):
    # 挡风玻璃：外面一圈 0.8mm 深的窗框凹槽，中间按可视区 +0.5 开通
    b = b.cut(rrect_y(W / 2, SCR_ZC, -1, VA_L + 9, VA_W + 9, 1.8, 4))
    b = b.cut(rrect_y(W / 2, SCR_ZC, -1, VA_L + 1, VA_W + 1, T + 2, 1.5))
    # 屏幕安装柱（M1.7 自攻：屏幕安装孔 Ø1.85，2026-12-21 人实测，M2 穿不过；玻璃前表面贴住前壁内面）
    for hx in (SCR_X0 + HOLE_IN, SCR_X0 + MOD_L - HOLE_IN):
        for hz in (SCR_Z0 + HOLE_IN, SCR_Z0 + MOD_W - HOLE_IN):
            b = b.union(cyl_y(hx, hz, T - 0.5, 5.0, GLASS_TO_PCB + 0.5))
            b = b.cut(cyl_y(hx, hz, 1.2, 1.4, T + GLASS_TO_PCB))   # M1.7 自攻底孔（FDM 打出来约 1.2–1.3）；2026-12-21 往前壁里多钻进去 1.3（前面留 1.2 不穿），螺丝能吃 3.5 深，用 M1.7×4–5
    # 路牌（凸起，字后面单独加）
    x0, x1, z0, z1 = SIGN
    b = b.union(rrect_y((x0 + x1) / 2, (z0 + z1) / 2, -1.5, x1 - x0, z1 - z0, 2.0, 2.5))
    # 车灯 + 喇叭：凸起的灯圈 + 按键孔
    for name, x in BTN_X.items():
        ring = 22.0 if "车灯" in name else 17.0
        b = b.union(cyl_y(x, BTN_Z, -1.5, ring, 2.0))
        b = b.cut(cyl_y(x, BTN_Z, -3, BTN_D, T + 5))
    # 嘴 = 格栅：凹进 1mm；左边 3 条缝后面是蜂鸣器，中间 Ø8 吹气口，右边 3 条缝后面是箱外温湿度 + TVOC 小隔间
    b = b.cut(rrect_y(W / 2, MOUTH_ZC, -1, 66, 24, 2.0, 10))
    for x in (34, 42, 50, 70, 78, 86):
        b = b.cut(rrect_y(x, MOUTH_ZC, -2, 3.0, 15, T + 4, 1.4))
    b = b.cut(cyl_y(60, MOUTH_ZC, -2, 8.0, T + 4))
    b = b.union(cyl_y(60, MOUTH_ZC, T - 0.5, 12.0, 6.5).cut(cyl_y(60, MOUTH_ZC, T - 1, 8.0, 8)))      # 吹嘴插座
    b = b.union(cyl_y(42, MOUTH_ZC, T - 0.5, 15.6, 8.5).cut(cyl_y(42, MOUTH_ZC, T - 1, 12.4, 10)))   # 蜂鸣器座（Ø12 有源蜂鸣器，按实物改）
    pocket = blk(65, 92, T - 0.5, 22, T - 0.5, 34).cut(blk(66.6, 90.4, T - 1, 20.4, T - 1, 32.4))    # 传感器小隔间，和车里的热空气隔开
    pocket = pocket.cut(cyl_y(78, 18, 19, 7, 4))                                                     # 出线孔（装好后用胶泥堵）
    # 两个模块立着插进同一条槽（AHT30 左、SGP41 右），传感器那面朝格栅；托座把模块垫高，芯片对着格栅缝
    sl = SENS_SLOT
    seat = blk(66.4, 90.6, sl["y0"] - 2.0, sl["y0"] + sl["w"] + 2.0, T - 0.5, sl["z_seat"] + 4)
    seat = seat.cut(blk(66.0, 91.0, sl["y0"], sl["y0"] + sl["w"], sl["z_seat"], sl["z_seat"] + 5))
    seat = seat.cut(blk(66.0, 91.0, sl["y0"] - 2.5, sl["y0"], sl["z_seat"] + 1.5, sl["z_seat"] + 5))   # 前面那条筋矮一点，让开模块正面的元件
    pocket = pocket.union(seat)
    return b.union(pocket)


def side_features(b):
    for (y0, y1) in WINDOWS:
        yc, d = (y0 + y1) / 2, y1 - y0
        zc, h = (WIN_Z[0] + WIN_Z[1]) / 2, WIN_Z[1] - WIN_Z[0]
        for x0 in (-1.0, W - 1.0):                                   # 左右两侧：窗框凹 1mm
            b = b.cut(rrect_x(yc, zc, x0, d, h, 2.0, 6))
            for z in (89, 96, 103, 110):                             # 百叶缝（贯通）
                b = b.cut(rrect_x(yc, z, x0 - 2, d - 8, 3.0, T + 4, 1.4))
    # 右侧车门（外侧）：1.2mm 宽的门缝刻线
    door = rrect_x(23, 60, W - 0.8, 34, 104, 2, 6).cut(rrect_x(23, 60, W - 1.2, 31.6, 101.6, 3, 4.8))
    b = b.union(rrect_x(118, 66, -0.8, 156, 3.0, 1.0, 1.2))                   # 腰线（左侧）
    b = b.union(rrect_x(117, 66, W - 0.2, 146, 3.0, 1.0, 1.2))                # 腰线（右侧，车门后面）
    b = b.cut(door)
    b = b.cut(cyl_x(SW["y"], SW["z"], W - T - 1, SW["d"], T + 2))              # 门把手 = 补水 / 排水方向开关
    for y in range(46, 187, 7):                                                # 右侧下部进风缝（给电源隔仓）
        b = b.cut(rrect_x(y, 20, W - T - 1, 3.0, 12, T + 2, 1.4))
    # 托板滑轨（左壁内侧，前后各一条）：托板从上往下插，底部有挡块
    c = CAR
    xs0, xs1 = c["x0"] - 0.2, c["x0"] + c["t"] + 0.2
    for ya, yb, sa, sb in ((c["y0"] - 4, c["y0"] + 3.5, c["y0"] - 0.4, c["y0"] + 3.6),
                           (c["y1"] - 3.5, c["y1"] + 4, c["y1"] - 3.6, c["y1"] + 0.4)):
        rail = blk(T - 0.5, xs1 + 2.1, ya, yb, c["z0"] - 2.2, 133).cut(blk(xs0, xs1, sa, sb, c["z0"] - 0.2, 140))
        b = b.union(rail)
    return b


def rear_features(b):
    y_out = D
    b = b.cut(rrect_y(IEC["xc"], IEC["zc"], D - T - 1, IEC["w"], IEC["h"], T + 2, 0))             # 品字插座卡口
    pe = PERI                                                                     # 蠕动泵：电机从车外插进来，安装板贴车尾外面，两颗 M3 螺丝 + 车里螺母
    b = b.cut(cyl_y(pe["xc"], pe["zc"], D - T - 1, pe["wall_hole"], T + 4))
    for hx, hz in peri_holes():
        b = b.cut(cyl_y(hx, hz, D - T - 1, pe["hole_d"], T + 4))
    b = b.cut(rrect_y(CABLE["xc"], CABLE["zc"], D - T - 1, CABLE["w"], CABLE["h"], T + 2, 8))    # 线缆出口
    lz = CABLE["zc"] - CABLE["h"] / 2 - 10                                          # 扎带座放在出口下面
    lug = blk(CABLE["xc"] - 12, CABLE["xc"] + 12, D - T - 11.5, D - T + 0.5, lz, lz + 8)            # 扎带座：扎带穿过下面的通道，箍住线束
    lug = lug.cut(blk(CABLE["xc"] - 13, CABLE["xc"] + 13, D - T - 9, D - T - 4, lz + 1, lz + 4))
    b = b.union(lug)
    for z in TAIL_Z:                                                            # 尾巴插销孔 + 里面的加厚座
        b = b.union(cyl_y(60, z, D - T - 5, 11.0, 5.5))
        b = b.cut(cyl_y(60, z, D - T - 6, 5.0 + PIN_CLR, T + 8))
    return b


def peri_holes():
    import math as _m
    pe = PERI
    a, r = _m.radians(pe["ear_deg"]), pe["hole_pitch"] / 2
    return [(pe["xc"] + sg * r * _m.cos(a), pe["zc"] + sg * r * _m.sin(a)) for sg in (1, -1)]


def bay_and_floor(b):
    wx, wy, top, t = BAY["x_wall"], BAY["y_wall"], BAY["top"], BAY["wall"]
    inner = blk(wx, wx + t, wy, D - T + 0.5, T - 0.5, top)
    front = blk(wx, W - T + 0.5, wy, wy + t, T - 0.5, top)
    bay = inner.union(front)
    bay = bay.cut(blk(wx - 1, wx + t + 1, 150, 162, top - 13, top + 1))        # 12V 线出口（隔仓墙上沿的缺口，靠电源接线端子那头）
    for y in (45, 100, 150):                                                    # 盖子螺丝柱
        bay = bay.union(cyl_z(wx + 1, y, top - 12, 7.0, 12).cut(cyl_z(wx + 1, y, top - 11, 2.5, 12)))
    for x in (PSU["x0"] + 1.5, PSU["x0"] + PSU["w"] - 3.5):                      # 电源垫高 10mm 的托条
        bay = bay.union(blk(x, x + 2, PSU["y0"] + 2, PSU["y0"] + PSU["d"] - 2, T - 0.5, PSU["z0"]))
    bay = bay.union(blk(PSU["x0"] + 2, PSU["x0"] + PSU["w"] - 2, PSU["y0"] + PSU["d"] + 1, PSU["y0"] + PSU["d"] + 3, T - 0.5, 22))  # 后挡
    # 2026-12-18：电源不靠螺丝孔（照片只能量到 ±2mm），两侧竖筋夹住厚度方向、隔仓盖下面的筋压住顶 → 四面都顶住，不会晃
    # 2026-12-19 改：原来 8 宽、到 z 92.5，挖孔审计发现右边那根正好堵死右侧下部一条进风缝（y 53、y 137），还挡住侧窗最下一排百叶的一截。
    # 改成 3 宽、放在两条进风缝中间（进风缝 y = 46 + 7k，宽 3 → 中间空 4），顶到 z 86（百叶最低 87.5）
    for yc in (56.5, 133.5):
        bay = bay.union(blk(wx + t - 0.5, PSU["x0"] - 0.25, yc - 1.5, yc + 1.5, PSU["z0"], 86))
        bay = bay.union(blk(PSU["x0"] + PSU["w"] + 0.25, W - T + 0.5, yc - 1.5, yc + 1.5, PSU["z0"], 86))
    # 气泵：四个角的挡块（8mm 高），下面垫泡棉、上面一条魔术贴扎带
    a = AIRP
    for (x0, x1, y0, y1) in ((a["x0"] - 2.3, a["x0"] - 0.3, a["y0"] + 5, a["y0"] + 20), (a["x0"] - 2.3, a["x0"] - 0.3, a["y0"] + a["d"] - 20, a["y0"] + a["d"] - 5),
                             (a["x0"] + a["w"] + 0.3, a["x0"] + a["w"] + 2.3, a["y0"] + 5, a["y0"] + 20), (a["x0"] + a["w"] + 0.3, a["x0"] + a["w"] + 2.3, a["y0"] + a["d"] - 20, a["y0"] + a["d"] - 5),
                             (a["x0"] + 4, a["x0"] + a["w"] - 4, a["y0"] + a["d"] + 0.3, a["y0"] + a["d"] + 2.3)):
        bay = bay.union(blk(x0, x1, y0, y1, T - 0.5, T + 8))
    # 扎带座：扎带沿 x 方向从桥下面穿过，绕过气泵。2026-12-18 修：原来的通道在 y 方向也切穿了，桥面和底座断开（浮空），
    # 改成 8 宽、通道 4×2 只切中间，两边各留 2mm 侧壁把桥面连在底座上
    for y in (a["y0"] + 22, a["y0"] + a["d"] - 30):
        lug = blk(a["x0"] + a["w"] + 2.3, a["x0"] + a["w"] + 7, y, y + 8, T - 0.5, T + 5).cut(blk(a["x0"] + a["w"] + 2, a["x0"] + a["w"] + 8, y + 2, y + 6, T + 1, T + 3))
        bay = bay.union(lug)
    b = b.union(bay)
    for (x, y) in [(100, 100), (100, 185), (20, 60), (55, 150), (100, 14)]:      # 漏水孔（2026-12-19 (100,170) → (100,185)：原来落在右后肉垫脚的插孔里，被脚的插销堵住）
        b = b.cut(cyl_z(x, y, -1, 4.0, T + 2))
    for (x, y) in PAWS:                                                         # 肉垫脚插孔
        b = b.cut(cyl_z(x, y, -1, 5.8 + PIN_CLR, T + 2))
        b = b.union(cyl_z(x, y, T - 0.5, 11, 4).cut(cyl_z(x, y, T - 1, 5.8 + PIN_CLR, 6)))
    return b


def sign_text():
    """路牌上的字“番茄站”（凸 0.8mm）。字体：Windows 自带微软雅黑。"""
    x0, x1, z0, z1 = SIGN
    try:
        t = cq.Workplane("XY").text("番茄站", 9.0, 0.8, fontPath="C:/Windows/Fonts/simhei.ttf", halign="center", valign="center")
        t = t.rotate((0, 0, 0), (1, 0, 0), 90).translate(((x0 + x1) / 2, -1.5, (z0 + z1) / 2))
        bb = t.val().BoundingBox()
        return t.translate((0, -1.5 - bb.ymax, 0)) if bb.ymax > -1.5 else t
    except Exception as e:  # 没有字体就不刻字
        print("路牌字跳过：", e)
        return None


# ================= 车顶和小件 =================
EARS = [(24.0, 30.0, 12.0), (96.0, 30.0, -12.0)]   # 猫耳：x、y（耳朵中心）、向外歪的角度
# 2026-12-18 人定：计泡器放车外、车顶前面竖着，像越野车的通气管（吹气时看得见冒泡）。放在车顶正中、两只猫耳中间、吹嘴正上方。人实测计泡器：总长 50，两头各 12.5，
# 中间 25 长、Ø14.5 → 13（两头的外径没量，按 Ø10 画）。气管外径 6.5（2026-12-21 人实测）：车顶孔 Ø10 / Ø8 都穿得过；背后 U 槽 2026-12-21 从 Ø7 改 Ø7.4。下口进（从吹嘴、经止回阀上来），上口出（管子绕到通气管背后，从第二个孔回到车里去线缆出口）。
SNORK = dict(x=60.0, y=50.0, base=(22.0, 40.0, 4.0), cnt_d=14.5, cnt_end=12.5, cnt_mid=25.0, cnt_len=50.0, end_d=10.0,
             in_hole=10.0, back_dy=19.0, back_hole=8.0, peg_dx=8.5, peg_dy=12.0)
# 止回阀 ×2（人实测：总长 82，两头 Ø14 × 12.5，中间 Ø20 × 57）：一个给气泵（防水倒流进气泵），一个给吹气（防箱里的气倒流到嘴、计泡器的水倒流）。
# 都平躺在气泵上面，沿车长方向，和气泵一起被两根扎带绑住，不用另做支架。
CHKV = dict(d=20.0, l=82.0, y0=21.0, z0=58.0, x=(43.0, 63.5))


def outer_solid():
    o = rbox(0, 0, 0, W, D, H, R_V, R_TOP)
    return o.faces("<Z").edges().fillet(R_BOT)


def roof(sh):
    r = sh.intersect(blk(-5, W + 5, -5, D + 5, SPLIT, H + 5))
    o = rbox(T + CLR, T + CLR, SPLIT - LIP_H, W - 2 * (T + CLR), D - 2 * (T + CLR), LIP_H + 0.5, R_V - T - CLR)
    i = rbox(T + CLR + LIP_T, T + CLR + LIP_T, SPLIT - LIP_H - 1, W - 2 * (T + CLR + LIP_T), D - 2 * (T + CLR + LIP_T), LIP_H + 3, R_V - T - CLR - LIP_T)
    # 2026-12-18 修：止口外面离车顶内壁有 CLR 间隙，原来只伸到分界线上面 0.5，和车顶不相连（浮空的一圈）。
    # 加一圈 1.8 高的连接环：从车顶内壁（往壁里吃 0.2）到止口里面，在分界线以上、车身碰不到。
    # 高度要比内框 i 的顶（SPLIT + 2）低，不然中间会多出一层封死车顶的薄板
    o2 = rbox(T - 0.2, T - 0.2, SPLIT, W - 2 * (T - 0.2), D - 2 * (T - 0.2), 1.8, R_V - T + 0.2)
    lip = o.union(o2).cut(i).cut(blk(-1, 12, CAR["y0"] - 6, CAR["y1"] + 6, 0, H))   # 左壁让开控制板托板
    r = r.union(lip)
    for x, y, _ in EARS:                                                        # 猫耳插销孔（穿过车顶壁）
        r = r.cut(cyl_z(x, y, 100, 3.0 + PIN_CLR, 60))
    r = r.cut(cyl_z(60, 100, H - 3, 4.0 + PIN_CLR, 4))                                    # 番茄蒂插销孔
    sk = SNORK                                                                  # 通气管（计泡器座）：进气管孔、回气管孔、两个插销孔
    r = r.cut(cyl_z(sk["x"], sk["y"], H - 10, sk["in_hole"], 20))
    r = r.cut(cyl_z(sk["x"], sk["y"] + sk["back_dy"], H - 10, sk["back_hole"], 20))
    for sx in (-1, 1):
        r = r.cut(cyl_z(sk["x"] + sx * sk["peg_dx"], sk["y"] + sk["peg_dy"], H - 10, 3.0 + PIN_CLR, 20))
    return r


def snorkel():
    """车顶前面的“通气管”：底座贴车顶（两根插销 + VHB），前面开口的 C 形夹夹住计泡器中间那段（正面看得见冒泡），
    背后一条竖脊，脊背上一道 U 槽让计泡器上口出来的管子绕回来、从后面的孔回到车里。"""
    sk = SNORK
    bw, bd, bh = sk["base"]
    x, y, z0 = sk["x"], sk["y"], H
    base = rbox(x - bw / 2, y - 10, z0, bw, bd, bh, 5)
    base = base.cut(cyl_z(x, y, z0 - 1, sk["in_hole"], bh + 2)).cut(cyl_z(x, y + sk["back_dy"], z0 - 1, sk["back_hole"], bh + 2))
    zc0 = z0 + bh + sk["cnt_end"]                                              # 计泡器中间那段的底
    ring = cyl_z(x, y, zc0 + 1, sk["cnt_d"] + 6, sk["cnt_mid"] - 2).cut(cyl_z(x, y, zc0, sk["cnt_d"] + 0.3, sk["cnt_mid"] + 2))
    ring = ring.cut(blk(x - 5, x + 5, y - 20, y, zc0, zc0 + sk["cnt_mid"] + 1))   # 前面开 10 宽的口：看得见，也能把计泡器按进去
    spine = blk(x - 6, x + 6, y + sk["cnt_d"] / 2 + 1.5, y + sk["back_dy"] + 1.5, z0 + bh - 0.5, zc0 + sk["cnt_mid"] - 1)   # 后边留约 6.8 宽的口（FDM 打出来约 6.5），Ø6.5 管按进槽里卡住
    groove = cyl_z(x, y + sk["back_dy"], z0 + bh - 1, 7.4, sk["cnt_mid"] + sk["cnt_end"] + 5)   # 背后回气管的 U 槽
    body = base.union(ring).union(spine.cut(groove))
    body = body.cut(cyl_z(x, y + sk["back_dy"], z0 - 1, sk["back_hole"], bh + 2))   # 2026-12-19 竖脊往底座里吃 0.5，把回气孔顶上堵了一圈 → 并完再挖一次
    for sx in (-1, 1):
        body = body.union(cyl_z(x + sx * sk["peg_dx"], y + sk["peg_dy"], z0 - 5, 3.0, 5.2))
    return body


def ear(x, y, tilt, sh):
    """猫耳：圆角三角，底面按车顶曲面切齐，插销穿进车顶的孔。"""
    tri = cq.Workplane("XZ").polyline([(-15, -14), (15, -14), (2, 34)]).close().extrude(-9)
    tri = tri.edges("|Y").fillet(4.0)
    inner = cq.Workplane("XZ").polyline([(-8.5, 6), (7.5, 6), (1.8, 25)]).close().extrude(1.0)   # 前面凹进去的内耳（涂粉色）
    tri = tri.cut(inner.translate((0, 0.01, 0)))
    tri = tri.rotate((0, 0, 0), (0, 1, 0), tilt).translate((x, y - 4, H - 6))
    tri = tri.cut(outer_solid())
    peg = cyl_z(x, y, 100, 3.0, 60).intersect(sh)
    return tri.union(peg)


def calyx():
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        r = 21.0 if i % 2 == 0 else 6.5
        pts.append((r * math.cos(a), r * math.sin(a)))
    star = cq.Workplane("XY").polyline(pts).close().extrude(2.5).edges("|Z").fillet(1.2)
    stem = cyl_z(0, 0, 2.5, 5.0, 9).faces(">Z").edges().fillet(1.5)
    peg = cyl_z(0, 0, -3.5, 4.0, 3.5)
    return star.union(stem).union(peg).translate((60, 100, H))


def paw(x, y):
    pad = cq.Workplane("XY").ellipse(12, 17).extrude(10).edges("<Z").fillet(2.5).edges(">Z").fillet(1.0)
    peg = cyl_z(0, 0, 10, 5.8, 4.5)
    return pad.union(peg).translate((x, y, -10))


def tail():
    """尾巴 = 提手：圆截面扫掠，两头平面贴车尾，各带一根 Ø5 插销。"""
    z0, z1 = TAIL_Z
    pts = [(60, D, z0), (60, D + 20, z0 + 2), (60, D + 33, (z0 + z1) / 2), (60, D + 20, z1 - 1), (60, D, z1)]
    edge = cq.Edge.makeSpline([cq.Vector(*p) for p in pts], tangents=[cq.Vector(0, 1, 0), cq.Vector(0, -1, 0)])
    path = cq.Wire.assembleEdges([edge])
    prof = cq.Wire.makeCircle(6.0, cq.Vector(*pts[0]), cq.Vector(0, 1, 0))
    t = cq.Workplane("XY").add(cq.Solid.sweep(prof, [], path, makeSolid=True, isFrenet=True))
    for z in TAIL_Z:
        t = t.union(cyl_y(60, z, D - T - 4.5, 5.0, T + 4.5 + 0.5))
    return t


def carrier():
    """控制板托板：平放打印。四个 M3 自攻柱对准控制板安装孔；中间挖空省料、让线穿过；顶上一个提手孔。"""
    c, p = CAR, PCB
    x1 = c["x0"] + c["t"]
    pl = blk(c["x0"], x1, c["y0"] + 0.2, c["y1"] - 0.2, c["z0"], c["z1"])
    for (ya, yb, za, zb) in ((40, 92, 50, 120), (100, 158, 50, 120)):
        pl = pl.cut(blk(c["x0"] - 1, x1 + 1, ya, yb, za, zb).edges("|X").fillet(6))
    pl = pl.cut(blk(c["x0"] - 1, x1 + 1, 84, 114, c["z1"] - 9, c["z1"] - 3).edges("|X").fillet(2.5))   # 提手孔
    for hx, hy in PCB_HOLES:
        y, z = p["y0"] + hx, p["z0"] + hy
        pl = pl.union(cyl_x(y, z, x1 - 0.5, 7.0, c["standoff"] + 0.5).cut(cyl_x(y, z, x1 - 1, 2.5, c["standoff"] + 2)))
    return pl


def bay_lid():
    wx, top = BAY["x_wall"], BAY["top"]
    lid = blk(wx + 0.3, W - T - 0.3, BAY["y_wall"] + 0.3, D - T - 0.3, top, top + 2)
    lid = lid.edges("|Z").fillet(1.0)
    for y in (45, 100, 150):
        lid = lid.cut(cyl_z(wx + 1, y, top - 1, 3.4, 4))
        lid = lid.union(blk(wx + 0.3, wx + 6, y - 6, y + 6, top, top + 2).cut(cyl_z(wx + 1, y, top - 1, 3.4, 4)))
    for y in range(40, 186, 12):                                               # 散热缝（2mm 宽，手指伸不进去）
        lid = lid.cut(blk(wx + 10, W - T - 6, y, y + 2, top - 1, top + 3))
    pz = PSU["z0"] + PSU["h"] + 0.3                                            # 压住电源顶的两条筋（2026-12-18）
    for y in (PSU["y0"] + 30, PSU["y0"] + PSU["d"] - 30):
        lid = lid.union(blk(PSU["x0"] + 3, PSU["x0"] + PSU["w"] - 3, y, y + 3, pz, top + 0.5))
    return lid


# ================= 内部零件占位（只用来查碰撞，不打印）=================
def dummies():
    p, s, iec = PCB, PSU, IEC
    x_pcb = CAR["x0"] + CAR["t"] + CAR["standoff"]
    out = {
        "控制板": blk(x_pcb, x_pcb + p["t"], p["y0"], p["y0"] + p["L"], p["z0"], p["z0"] + p["Hh"]),
        "控制板上的元件": blk(x_pcb + p["t"], x_pcb + p["t"] + p["comp"], p["y0"] + 2, p["y0"] + p["L"] - 2, p["z0"] + 8, p["z0"] + p["Hh"] - 2),
        "电源 LRS-100-12": blk(s["x0"], s["x0"] + s["w"], s["y0"], s["y0"] + s["d"], s["z0"], s["z0"] + s["h"]),
        "品字插座（板后部分）": blk(iec["xc"] - iec["w"] / 2 + 0.5, iec["xc"] + iec["w"] / 2 - 0.5, D - T - iec["depth"], D - T, iec["zc"] - iec["h"] / 2 + 0.5, iec["zc"] + iec["h"] / 2 - 0.5),
        "蠕动泵电机（车里）": cyl_y(PERI["xc"], PERI["zc"], D - T - PERI["motor_l"] - PERI["term"], PERI["motor_d"], PERI["motor_l"] + PERI["term"] - 0.2),
        "蠕动泵安装板（车外，贴车尾）": blk(PERI["xc"] - PERI["plate_w"] / 2, PERI["xc"] + PERI["plate_w"] / 2, D + 0.2, D + 0.2 + PERI["plate_t"],
                                   PERI["zc"] - PERI["plate_h"] / 2, PERI["zc"] + PERI["plate_h"] / 2),
        "蠕动泵泵头（车外，管口朝竖线槽）": blk(PERI["xc"] + PERI["head_x0"], PERI["xc"] + PERI["head_x1"], D + 0.3 + PERI["plate_t"], D + 0.2 + PERI["head_d"],
                                     PERI["zc"] - PERI["head_h"] / 2, PERI["zc"] + PERI["head_h"] / 2),
        "气泵（垫泡棉）": blk(AIRP["x0"], AIRP["x0"] + AIRP["w"], AIRP["y0"], AIRP["y0"] + AIRP["d"], AIRP["z0"], AIRP["z0"] + AIRP["h"]),
        # 2026-12-18 人说：出气口在端面中间，和电源线不在同一头 → 出气嘴朝车尾，电源线从车头那头出来。出气嘴尺寸没量，按 Ø6 × 8 画
        "气泵出气嘴（朝车尾）": cyl_y(AIRP["x0"] + AIRP["w"] / 2, AIRP["z0"] + AIRP["h"] / 2, AIRP["y0"] + AIRP["d"], 6.0, 8.0),
        # 2026-12-19 人选 B：漏水模块的比较器小板放巴士里（最干燥，旋钮好调），VHB 竖贴在电源隔仓墙的左面（低压这一面）。
        # 2026-12-19 人拍照 photo/水滴传感器：小板约 32×15，两头排针横着伸出约 6，插上杜邦线总长约 60；长边沿车长方向
        # （y 106 起：前面 y ≤ 103 是吹气止回阀）
        "漏水比较器小板（贴隔仓墙左面）": blk(BAY["x_wall"] - 7, BAY["x_wall"], 106, 166, 60, 76),
        "止回阀（增氧）": cyl_y(CHKV["x"][0], CHKV["z0"] + CHKV["d"] / 2, CHKV["y0"], CHKV["d"], CHKV["l"]),
        "止回阀（吹气）": cyl_y(CHKV["x"][1], CHKV["z0"] + CHKV["d"] / 2, CHKV["y0"], CHKV["d"], CHKV["l"]),
        "计泡器（车顶通气管里）": cyl_z(SNORK["x"], SNORK["y"], H + SNORK["base"][2] + 0.2, SNORK["end_d"], SNORK["cnt_end"] - 0.2)
                                .union(cyl_z(SNORK["x"], SNORK["y"], H + SNORK["base"][2] + SNORK["cnt_end"], SNORK["cnt_d"], SNORK["cnt_mid"]))
                                .union(cyl_z(SNORK["x"], SNORK["y"], H + SNORK["base"][2] + SNORK["cnt_end"] + SNORK["cnt_mid"], SNORK["end_d"], SNORK["cnt_end"])),
        "屏幕模块（含排针）": blk(SCR_X0, SCR_X0 + MOD_L, T + GLASS_TO_PCB, T + GLASS_TO_PCB + 1.2 + 11.3, SCR_Z0, SCR_Z0 + MOD_W),
        "方向开关": blk(W - T - SW["nut"] - SW["body"][2] - SW["pins"], W - T - SW["nut"], SW["y"] - SW["body"][1] / 2, SW["y"] + SW["body"][1] / 2,
                     SW["z"] - SW["body"][0] / 2, SW["z"] + SW["body"][0] / 2),
        # 蜂鸣器压进前壁的圆座（x = 42），板子往左伸、排针朝左
        "蜂鸣器": cyl_y(42, MOUTH_ZC, T + 0.2, BUZ["d"], BUZ["h"] - 0.2),
        "蜂鸣器模块板子": blk(42 + BUZ["d"] / 2 - BUZ["board_l"], 42 + BUZ["d"] / 2, T + BUZ["h"], T + BUZ["h"] + BUZ["board_t"] + 2.5,
                         MOUTH_ZC - BUZ["board_w"] / 2, MOUTH_ZC + BUZ["board_w"] / 2),
    }
    x = SENS_SLOT["x"]
    for (n, (w, h)), x0 in zip(SENS.items(), x):                    # 板子 1.6 + 正面元件 1.2；排针朝上
        out[f"{n} 模块"] = blk(x0, x0 + w, SENS_SLOT["y0"] + 0.15, SENS_SLOT["y0"] + 1.75, SENS_SLOT["z_seat"], SENS_SLOT["z_seat"] + h)
        out[f"{n} 元件"] = blk(x0 + 1, x0 + w - 1, SENS_SLOT["y0"] - 1.5, SENS_SLOT["y0"] + 0.1, SENS_SLOT["z_seat"] + 2, SENS_SLOT["z_seat"] + h - 3)
    for name, x in BTN_X.items():
        out[f"按键 {name}"] = cyl_y(x, BTN_Z, T, 15.0, 20)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sh = shell()
    body = sh.intersect(blk(-5, W + 5, -5, D + 50, -5, SPLIT))
    body = front_features(body)
    body = side_features(body)
    body = rear_features(body)
    body = bay_and_floor(body)
    txt = sign_text()
    if txt is not None:
        body = body.union(txt)
    rf = roof(sh)
    parts = {
        "body": (body, (0.91, 0.33, 0.25)),
        "roof": (rf, (0.91, 0.33, 0.25)),
        "bay_lid": (bay_lid(), (0.35, 0.35, 0.35)),
        "ear_left": (ear(*EARS[0], sh), (0.91, 0.33, 0.25)),
        "ear_right": (ear(*EARS[1], sh), (0.91, 0.33, 0.25)),
        "calyx": (calyx(), (0.25, 0.56, 0.23)),
        "tail": (tail(), (0.91, 0.33, 0.25)),
        "carrier": (carrier(), (0.85, 0.85, 0.8)),
        "snorkel": (snorkel(), (0.91, 0.33, 0.25)),
    }
    for i, (x, y) in enumerate(PAWS):
        parts[f"paw_{i + 1}"] = (paw(x, y), (0.35, 0.17, 0.13))

    info = {"外形（不含脚、耳朵、尾巴）": [W, D, H], "壁厚": T, "车顶分界 z": SPLIT,
            "屏幕": {"模块左下角 x,z": [round(SCR_X0, 2), SCR_Z0], "可视区窗口": [round(VA_L + 1, 2), round(VA_W + 1, 2)],
                     "安装孔距": [round(MOD_L - 2 * HOLE_IN, 2), round(MOD_W - 2 * HOLE_IN, 2)], "螺丝": "M1.7 自攻 ×4（屏幕孔 Ø1.85）"},
            "零件": {}, "问题": []}
    for name, (shape, _) in parts.items():
        v = shape.val()
        if not v.isValid():
            info["问题"].append(f"{name} 几何体无效")
        ns = len(shape.solids().vals())                                          # 2026-12-18 加：一个打印件必须是一整块，多出来的块打印时会掉
        if ns != 1:
            info["问题"].append(f"{name} 由 {ns} 块不相连的实体组成（有浮空的部分）")
        bb = v.BoundingBox()
        info["零件"][name] = {"体积 cm3": round(v.Volume() / 1000, 1),
                              "外形": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)]}

    # 碰撞检查：内部零件之间、内部零件和外壳之间
    dm = dummies()
    solids = {"车身": body, "车顶": rf, "隔仓盖": parts["bay_lid"][0], "托板": parts["carrier"][0], "尾巴": parts["tail"][0], "通气管": parts["snorkel"][0]}
    names = list(dm)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = dm[a].intersect(dm[b]).val().Volume()
            if v > 1:
                info["问题"].append(f"{a} 和 {b} 重叠 {v:.0f} mm³")
        for sname, s in solids.items():
            v = dm[a].intersect(s).val().Volume()
            if v > 1:
                info["问题"].append(f"{a} 碰到{sname} {v:.0f} mm³")

    for name, (shape, _) in parts.items():
        tol = (0.1, 0.25) if name == "tail" else (0.03, 0.08)                    # 尾巴是扫掠曲面，细分太密文件会到 70MB
        cq.exporters.export(shape, str(OUT / f"{name}.stl"), tolerance=tol[0], angularTolerance=tol[1])
    asm = cq.Assembly(name="tomato_bus")
    for name, (shape, c) in parts.items():
        asm.add(shape, name=name, color=cq.Color(*c))
    for name, shape in dm.items():
        asm.add(shape, name="占位_" + name, color=cq.Color(0.5, 0.7, 1.0, 0.4))
    asm.save(str(OUT / "bus.step"))
    dmb = {}
    for name, shape in dm.items():
        bb = shape.val().BoundingBox()
        dmb[name] = [round(bb.xmin, 1), round(bb.ymin, 1), round(bb.zmin, 1), round(bb.xmax, 1), round(bb.ymax, 1), round(bb.zmax, 1)]
    info["内部零件占位（xmin,ymin,zmin,xmax,ymax,zmax）"] = dmb
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: info[k] for k in ("零件", "问题")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
