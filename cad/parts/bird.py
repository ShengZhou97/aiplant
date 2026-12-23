"""小鸟：装微雪 ESP32-S3-CAM-OV5640 + 3020 腔体喇叭的 3D 打印外壳，站在顶板前沿的树枝支架上。

用法：.venv/Scripts/python.exe -X utf8 cad/parts/bird.py  → cad/out/bird/*.stl、bird.step、info.json
效果图：cad/parts/bird_render.py

坐标（小鸟自己的，单位 mm）：
  x 左右（0 = 中线）；y 向前（+y = 小鸟看的方向 = 朝展示盒里的植物）；z 向上，0 = 小鸟底面。
  小鸟面朝植物、背对人：摄像头在胸口往下 35° 拍整株；喇叭在背上（朝人）；两侧翅膀对着板上两个麦克风。

尺寸来源：
  - 板子 37×37mm，孔距 32.6，孔中心离板边 2.2，圆角 R2.25：docs/purchase/datasheet/ESP32-S3-CAM-size.jpg（官方图）
  - MIC1/MIC2 离板底约 20mm、离左右边约 1.5mm；BOOT / PWR 键离左右边约 7.4mm、离底约 1.6mm；
    摄像头排线座在正面中间、离底约 10mm：按官方尺寸图量的（比例 12.84 px/mm），到货用卡尺核对
  - 喇叭 3020（人买的 4Ω 3W）：30×20×5.5mm，参考 thingbits 同款 XHXDZ-2030-4R3W 的规格；
    同类 30×20 喇叭厚 5.5–6.1mm，所以槽按 30.6×20.6×6.5 留
  - OV5640 摄像头模组：官方只写镜头 4.1mm F2.8、对角 68°，没写外形——按常见 24 针 DVP 模组估 10×10×7（含镜座），
    排线按 ≥ 20mm 估。**到货实测**后改 CAM_* 再运行
  - 正面元件高 2.5、背面元件高 5（估，含 SPK / BAT 白色插座）：到货实测
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import cadquery as cq
from OCP.BRepBuilderAPI import BRepBuilderAPI_GTransform
from OCP.gp import gp_GTrsf, gp_Mat

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "cad/out/bird"

# ---- 外形：一个圆滚滚的蛋形 ----
C = (0.0, -5.0, 30.0)          # 椭球中心
A = (30.0, 27.0, 34.0)         # 外半轴 x, y, z
T = 2.0                        # 壁厚
SPLIT_Y = -3.0                 # 前后两半的分界（竖直面），前半装板子和摄像头，后半装喇叭
LIP, CLR = 3.0, 0.3

# ---- 板子（竖着放，正面朝 +y）----
B = 37.0
B_Z0 = 10.0                    # 板子下边离小鸟底面
B_ZC = B_Z0 + B / 2
B_Y = 0.0                      # 板子正面 y；背面 y = -1.6
HOLE = 32.6 / 2
FRONT_COMP, BACK_COMP = 2.5, 5.0
MIC = dict(z=B_Z0 + 20.0, x=B / 2 - 1.5)
BTN = dict(x=B / 2 - 7.4, z=B_Z0 + 1.6)
FPC_Z = B_Z0 + 10.0

# ---- 摄像头 ----
CAM_TILT = 55.0                # 向下（2026-12-17 由 35° 改：cad/camera_view.py 算出 35° 正对顶板 / 灯板，55° 对着整株中间）
PERCH_EXT = 50.0               # 2026-12-17 树枝加长 50mm：小鸟离前门远一些，视线不用那么陡就能从顶板前沿下面看进箱子
PERCH_SIDE = 50.0              # 2026-12-17 树枝从小鸟右边绕：横出 50mm 再往后，让开镜头视线
CAM_W, CAM_L = 10.0, 7.0       # 模组宽高（方形）、沿镜头方向长度（估）
CAM_LENS_D = 8.0               # 外壳镜头孔
CAM_Z = 20.0                   # 镜头孔中心高度（胸口）

# ---- 喇叭 3020 ----
SPK_W, SPK_H, SPK_T = 30.6, 20.6, 6.5
SPK_Y0 = -1.6 - BACK_COMP - 0.5  # 喇叭前面（朝板子）
SPK_ZC = B_ZC

# ---- 其它 ----
TYPEC = dict(y=-3.2, w=13.0, d=10.0)   # 底面 Type-C 插头孔（建议 90° 弯头线，见说明）
PEGS = [(-9.5, 0.0), (9.5, 0.0)]       # 底面定位销（插进支架）
SCREW_FLOOR = (0.0, -13.0)             # 底面 M3 自攻螺丝（从支架下面拧上来）
SCREW_TOP = (0.0, 52.0)                # 前后两半连接 M2 螺丝（从脸那边拧，人看不到）


def ellipsoid(a, c=C):
    s = cq.Solid.makeSphere(1.0, angleDegrees1=-90, angleDegrees2=90, angleDegrees3=360)
    g = gp_GTrsf()
    g.SetVectorialPart(gp_Mat(a[0], 0, 0, 0, a[1], 0, 0, 0, a[2]))
    sh = cq.Shape.cast(BRepBuilderAPI_GTransform(s.wrapped, g, True).Shape())
    return cq.Workplane().add(sh).translate(c)


def blk(x0, x1, y0, y1, z0, z1):
    return cq.Workplane().box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl(p, d, dia, length):
    return cq.Workplane().add(cq.Solid.makeCylinder(dia / 2, length, cq.Vector(*p), cq.Vector(*d)))


def surf_y(x, z, front=True, a=A):
    """椭球表面在 (x, z) 处的 y。"""
    k = 1 - (x / a[0]) ** 2 - ((z - C[2]) / a[2]) ** 2
    return C[1] + (1 if front else -1) * a[1] * math.sqrt(max(k, 0))


def surf_x(y, z, a=A):
    k = 1 - ((y - C[1]) / a[1]) ** 2 - ((z - C[2]) / a[2]) ** 2
    return a[0] * math.sqrt(max(k, 0))


INNER_A = tuple(v - T for v in A)


def inner():
    return ellipsoid(INNER_A).intersect(blk(-50, 50, -50, 50, T, 100))


def outer():
    return ellipsoid(A).intersect(blk(-50, 50, -50, 50, 0, 100))


def cam_frame():
    """镜头方向 d 和镜头孔中心 P。"""
    t = math.radians(CAM_TILT)
    d = (0.0, math.cos(t), -math.sin(t))
    P = (0.0, surf_y(0, CAM_Z), CAM_Z)
    return d, P


def cam_block(w, l, back_extra=0.0, shift=0.0):
    """沿镜头方向的方块：前面在 P 往里 shift 处，长 l（+back_extra 往后）。"""
    d, P = cam_frame()
    b = cq.Workplane().box(w, l + back_extra, w).translate((0, -(l + back_extra) / 2, 0))   # 前面在 y=0
    b = b.rotate((0, 0, 0), (1, 0, 0), -CAM_TILT)
    return b.translate((P[0] - d[0] * shift, P[1] - d[1] * shift, P[2] - d[2] * shift))


def body():
    b = outer().cut(inner())
    # 翅膀（两侧鼓起的水滴），麦克风孔开在翅膀的羽毛缝里
    for s in (-1, 1):
        xs = surf_x(-4, 30)
        w = ellipsoid((5.0, 15.0, 11.0), (s * (xs - 1.5), -4.0, 29.0)).rotate((s * xs, -4, 29), (s * xs + 1, -4, 29), 12)
        b = b.union(w.cut(inner()))
    # 板子 4 个 M2 安装柱（从前壁伸到板子正面）
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = (sx * HOLE, B_Y, B_ZC + sz * HOLE)
            b = b.union(cyl(p, (0, 1, 0), 5.0, 40).intersect(inner()))
    # 摄像头座：方套，镜头朝前下 35°
    b = b.union(cam_block(CAM_W + 4, CAM_L + 4, shift=0).intersect(inner()))
    # 喇叭套：从喇叭前面一直到后壁，后半有一圈挡边
    sz0, sz1 = SPK_ZC - SPK_H / 2, SPK_ZC + SPK_H / 2
    sleeve = blk(-SPK_W / 2 - 1.6, SPK_W / 2 + 1.6, -40, SPK_Y0, sz0 - 1.6, sz1 + 1.6).intersect(inner())
    b = b.union(sleeve)
    # 底面：M3 螺丝柱、定位销
    b = b.union(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], T), (0, 0, 1), 7.0, 5.0))
    for x, y in PEGS:
        b = b.union(cyl((x, y, 0.0), (0, 0, -1), 2.9, 3.0))
    # 顶部 M2 连接柱（横跨分界面）
    b = b.union(cyl((SCREW_TOP[0], -40, SCREW_TOP[1]), (0, 1, 0), 6.0, 80).intersect(inner()))
    # 尾巴：三片扇形羽毛，朝人往上翘
    ty = surf_y(0, 46, front=False)
    for yaw in (-24, 0, 24):
        f = ellipsoid((4.2, 13.0, 2.0), (0, -11.0, 0)).rotate((0, 0, 0), (1, 0, 0), -32).rotate((0, 0, 0), (0, 0, 1), yaw)
        b = b.union(f.translate((0, ty + 4.0, 46)).cut(inner()))
    # 脚趾（趴在树枝支架上）
    for s in (-1, 1):
        for ang in (-25, 0, 25):
            a = math.radians(ang)
            b = b.union(cyl((s * 6.5, 4.0, 1.5), (math.sin(a), math.cos(a), 0), 3.0, 9.0).intersect(blk(-50, 50, -50, 50, 0, 10)))

    # ---- 开孔 ----
    # 镜头孔、模组槽（从后面放进去）
    b = b.cut(cam_block(CAM_W + 0.4, CAM_L, back_extra=10, shift=T))
    d, P = cam_frame()
    b = b.cut(cyl((P[0] - d[0] * 4, P[1] - d[1] * 4, P[2] - d[2] * 4), d, CAM_LENS_D, 12))
    # 板子安装柱的自攻孔
    for sx in (-1, 1):
        for sz in (-1, 1):
            b = b.cut(cyl((sx * HOLE, B_Y, B_ZC + sz * HOLE), (0, 1, 0), 1.7, 8))
    # 麦克风孔：每边 3 条羽毛缝，中间那条穿透、正对麦克风，两边的只刻 1mm 深
    for s in (-1, 1):
        for i, y in enumerate((-4.0, 1.5, 7.0)):
            xs = surf_x(y, MIC["z"]) + 3.0          # 翅膀外表面附近
            x_in = MIC["x"] + 1 if i == 1 else xs - 2.0
            lo, hi = sorted((s * x_in, s * 45))
            b = b.cut(blk(lo, hi, y - 0.6, y + 0.6, MIC["z"] - 4, MIC["z"] + 4))
    # BOOT / PWR 牙签孔
    for s in (-1, 1):
        b = b.cut(cyl((s * BTN["x"], B_Y + 0.5, BTN["z"]), (0, 1, 0), 2.2, 40))
    # 喇叭槽（从前面放进去）和出声的格栅
    b = b.cut(blk(-SPK_W / 2, SPK_W / 2, SPK_Y0 - SPK_T, SPK_Y0 + 0.1, sz0, sz1))
    b = b.cut(blk(-SPK_W / 2 + 2.5, SPK_W / 2 - 2.5, -40, SPK_Y0 - SPK_T + 0.1, sz0 + 2.5, sz1 - 2.5).intersect(inner()))
    for i, z in enumerate((sz0 + 4, sz0 + 8, sz0 + 12, sz0 + 16)):
        half = SPK_W / 2 - 4 - abs(i - 1.5) * 2
        b = b.cut(blk(-half, half, -40, -18, z - 0.9, z + 0.9))
    # 底面：Type-C 插头孔、M3 螺丝孔
    b = b.cut(blk(-TYPEC["w"] / 2, TYPEC["w"] / 2, TYPEC["y"] - TYPEC["d"] / 2, TYPEC["y"] + TYPEC["d"] / 2, -1, T + 1))
    b = b.cut(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], -1), (0, 0, 1), 2.5, 7.0))
    # 顶部连接螺丝：从脸那边（朝植物，人看不到）拧进去；前半过孔 + 沉头，后半 M2 自攻孔
    yf = surf_y(0, SCREW_TOP[1])
    b = b.cut(cyl((SCREW_TOP[0], SPLIT_Y - 12, SCREW_TOP[1]), (0, 1, 0), 1.7, 60))
    b = b.cut(cyl((SCREW_TOP[0], SPLIT_Y, SCREW_TOP[1]), (0, 1, 0), 2.4, 40))
    b = b.cut(cyl((SCREW_TOP[0], yf - 2.5, SCREW_TOP[1]), (0, 1, 0), 4.2, 10))
    # 头顶番茄蒂的插孔
    b = b.cut(cyl((0, -2, 55), (0, 0, 1), 3.2, 20))
    # 侧面眼睛的插孔
    for s in (-1, 1):
        ex = surf_x(EYE[1], EYE[2])
        b = b.cut(cyl((s * (ex - 2.5), EYE[1], EYE[2]), (s, 0, 0), 2.2, 6))
    return b


EYE = (0.0, 9.0, 47.0)


def lip_ring():
    a2 = tuple(v - 1.5 for v in INNER_A)
    ring = ellipsoid(INNER_A).cut(ellipsoid(a2)).intersect(blk(-50, 50, SPLIT_Y - LIP, SPLIT_Y, T + 1, 100))
    return ring


def halves(b):
    front = b.intersect(blk(-60, 60, SPLIT_Y, 60, -10, 110)).union(lip_ring())
    front = front.cut(cyl((0, -2, 55), (0, 0, 1), 3.2, 20))                 # 2026-12-19：番茄蒂插孔骑在分界线上，止口圈把孔边补上了 0.6 → 加完止口再挖一次
    groove = ellipsoid(tuple(v + CLR for v in INNER_A)).cut(ellipsoid(tuple(v - 1.5 - CLR for v in INNER_A))).intersect(
        blk(-50, 50, SPLIT_Y - LIP - CLR, SPLIT_Y, T + 1 - CLR, 100))
    back = b.intersect(blk(-60, 60, -80, SPLIT_Y, -10, 110)).cut(groove)
    return front, back


def beak():
    """喙：短圆锥，朝前稍向下，尾端插销插进脸上的孔。"""
    z = 44.0
    y0 = surf_y(0, z) - 2.0
    t = math.radians(12)
    d = cq.Vector(0, math.cos(t), -math.sin(t))
    cone = cq.Workplane().add(cq.Solid.makeCone(5.0, 0.8, 9.0, cq.Vector(0, y0, z), d))
    return cone.union(cyl((0, y0 + 0.5, z), (0, -1, 0), 3.0, 4.0)).cut(ellipsoid(INNER_A))


def eye(s):
    ex = surf_x(EYE[1], EYE[2])
    dome = cq.Workplane().sphere(3.8).translate((s * (ex - 1.2), EYE[1], EYE[2])).cut(outer())
    peg = cyl((s * (ex - 0.5), EYE[1], EYE[2]), (-s, 0, 0), 2.0, 3.5)
    return dome.union(peg)


def crest():
    """头顶的番茄蒂（5 片小叶 + 茎），和巴士车顶的一样风格。"""
    top = C[2] + A[2] * math.sqrt(1 - (( -2 - C[1]) / A[1]) ** 2) - 1.0
    leaves = None
    for i in range(5):
        lf = ellipsoid((2.4, 7.0, 1.2), (0, 5.5, 0)).rotate((0, 0, 0), (0, 0, 1), i * 72 + 10)
        lf = lf.rotate((0, 0, 0), (1, 0, 0), 0)
        leaves = lf if leaves is None else leaves.union(lf)
    stem = cyl((0, 0, 0), (0.15, 0, 1), 2.6, 6.0)
    peg = cyl((0, 0, 0.5), (0, 0, -1), 3.0, 5.0)
    return leaves.union(stem).union(peg).translate((0, -2, top + 1.0))


def perch():
    """树枝支架：底座拧在顶板上，树枝从小鸟右边绕过来托住小鸟；Type-C 线在树枝里的孔道走回顶板。
    小鸟坐标里顶板前沿在 y = 50 + PERCH_EXT（小鸟中心在展示盒前面约 105mm）。
    2026-12-17 改成 L 形：原来树枝从小鸟脚下笔直伸向箱子，正好在镜头视线下面（人发现的）。
    现在树枝先往右横出 PERCH_SIDE，再往后接底座：离镜头水平距离 ≥ PERCH_SIDE，视线往下不到 35° 就碰不到它，
    而拍植株要的视线都在 35° 以下（cad/camera_view.py 用真实网格逐条视线检查）。"""
    E, S = PERCH_EXT, PERCH_SIDE
    PZ = 14.0
    pad = cyl((0, -4, -PZ), (0, 0, 1), 34.0, PZ)                       # 树桩（小鸟站在上面）
    pad = pad.faces(">Z").edges().fillet(2.0)
    arm1 = cyl((0, -4, -8), (1, 0, 0), 16.0, S)                         # 树枝：先往右横出去（在镜头后面）
    elbow = cq.Workplane().sphere(8.0).translate((S, -4, -8))
    arm2 = cyl((S, -4, -8), (0, 1, 0), 16.0, 96 + E)                    # 再往后伸到顶板
    knot = cyl((S, 40, -8), (0.9, 0.3, 0.6), 7.0, 11).union(cyl((S, 40 + E, -8), (0.9, -0.2, 0.6), 6.0, 9))   # 两个小树杈（朝外）
    base = blk(S - 22, S + 22, 58 + E, 92 + E, -PZ, -PZ + 6).edges("|Z").fillet(4)
    p = pad.union(arm1).union(elbow).union(arm2).union(knot).union(base)
    for y in (22, 47, 72, 97, 120):                                      # 树皮环纹
        ring = cyl((S, y, -8), (0, 1, 0), 18, 1.0).cut(cyl((S, y - 1, -8), (0, 1, 0), 15.0, 3))
        p = p.cut(ring)
    ring = cyl((S / 2, -4, -8), (1, 0, 0), 18, 1.0).cut(cyl((S / 2 - 1, -4, -8), (1, 0, 0), 15.0, 3))
    p = p.cut(ring)
    # 线孔道：Type-C 孔下面 → 往右 → 往后通到底座末端
    p = p.cut(blk(-5, S + 5, TYPEC["y"] - 5, TYPEC["y"] + 5, -12, -3))
    p = p.cut(blk(S - 5, S + 5, TYPEC["y"] - 5, 93 + E, -12, -3))
    p = p.cut(blk(-TYPEC["w"] / 2, TYPEC["w"] / 2, TYPEC["y"] - TYPEC["d"] / 2, TYPEC["y"] + TYPEC["d"] / 2, -3, 1))
    # 定位销孔、M3 螺丝孔（下面沉头）
    for x, y in PEGS:
        p = p.cut(cyl((x, y, -4), (0, 0, 1), 3.3, 5))
    p = p.cut(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], -PZ - 1), (0, 0, 1), 3.4, PZ + 2))
    p = p.cut(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], -PZ - 1), (0, 0, 1), 6.5, 6))
    # 底座两颗木螺丝
    for x in (S - 15, S + 15):
        p = p.cut(cyl((x, 78 + E, -PZ - 1), (0, 0, 1), 4.2, 10))
        p = p.cut(cq.Workplane().add(cq.Solid.makeCone(2.1, 4.5, 2.4, cq.Vector(x, 78 + E, -PZ + 3.6), cq.Vector(0, 0, 1))))
    return p


def posts_cut(w):
    """安装柱顶在板子正面（本来就要接触），检查碰撞时把柱子占的地方扣掉。"""
    for sx in (-1, 1):
        for sz in (-1, 1):
            w = w.cut(cyl((sx * HOLE, B_Y, B_ZC + sz * HOLE), (0, 1, 0), 5.4, FRONT_COMP + 1))
    return w


def dummies():
    d, P = cam_frame()
    sz0 = SPK_ZC - SPK_H / 2
    return {
        "板子（含正面元件 2.5）": posts_cut(blk(-B / 2, B / 2, B_Y - 1.6, B_Y + FRONT_COMP, B_Z0, B_Z0 + B)),
        "板子背面元件 5": blk(-B / 2 + 2, B / 2 - 2, B_Y - 1.6 - BACK_COMP, B_Y - 1.6, B_Z0 + 2, B_Z0 + B - 2),
        "喇叭 3020": blk(-15, 15, SPK_Y0 - 5.5, SPK_Y0, sz0 + 0.3, sz0 + 20.3),
        "摄像头模组（估）": cam_block(CAM_W, CAM_L, shift=T + 0.3),
        "Type-C 弯头插头": blk(-6, 6, TYPEC["y"] - 3.5, TYPEC["y"] + 3.5, -4, B_Z0),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    b = body()
    front, back = halves(b)
    parts = {"bird_front": front, "bird_back": back, "beak": beak(), "eye_left": eye(-1), "eye_right": eye(1),
             "crest": crest(), "perch": perch()}
    problems = []
    dm = dummies()
    for dn, dv in dm.items():
        for pn in ("bird_front", "bird_back", "perch"):
            if dn.startswith("Type-C") and pn == "perch":
                continue
            v = parts[pn].intersect(dv).val().Volume()
            if v > 1.0:
                problems.append(f"{dn} 碰到 {pn} {v:.0f} mm³")
    names = list(dm)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if names[i].startswith("板子") and names[j].startswith("板子"):
                continue
            v = dm[names[i]].intersect(dm[names[j]]).val().Volume()
            if v > 1.0:
                problems.append(f"{names[i]} 碰到 {names[j]} {v:.0f} mm³")
    # 摄像头排线：板上排线座到模组背面的距离
    d, P = cam_frame()
    back_c = (P[0] - d[0] * (T + 0.3 + CAM_L), P[1] - d[1] * (T + 0.3 + CAM_L), P[2] - d[2] * (T + 0.3 + CAM_L))
    flex = math.dist(back_c, (0, B_Y + 1, FPC_Z))
    info = {"零件": {}, "问题": problems,
            "摄像头排线最少要": f"{flex:.0f} mm（板上排线座到模组背面直线距离，排线要再长几毫米能弯）",
            "外形": f"{2 * A[0]:.0f}×{2 * A[1]:.0f}×{C[2] + A[2]:.0f} mm（不含喙、尾巴、番茄蒂）",
            "内部零件占位（xmin,ymin,zmin,xmax,ymax,zmax）": {}}
    for n, dv in dm.items():
        bb = dv.val().BoundingBox()
        info["内部零件占位（xmin,ymin,zmin,xmax,ymax,zmax）"][n] = [round(v, 2) for v in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)]
    asm = cq.Assembly()
    for n, p in parts.items():
        cq.exporters.export(p, str(OUT / f"{n}.stl"), tolerance=0.03, angularTolerance=0.1)
        bb = p.val().BoundingBox()
        info["零件"][n] = {"体积 cm3": round(p.val().Volume() / 1000, 1),
                         "外形 mm": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)]}
        asm.add(p, name=n)
    asm.save(str(OUT / "bird.step"))
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if not k.startswith("内部")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
