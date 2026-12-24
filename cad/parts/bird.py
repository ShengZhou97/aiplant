"""小鸟：装微雪 ESP32-S3-CAM-OV5640 + 配套方形喇叭的 3D 打印外壳，站在顶板前沿的树枝支架上。

用法：.venv/Scripts/python.exe -X utf8 cad/parts/bird.py  → cad/out/bird/*.stl、bird.step、info.json
效果图：cad/parts/bird_render.py

坐标（小鸟自己的，单位 mm）：
  x 左右（0 = 中线）；y 向前（+y = 小鸟看的方向 = 朝展示盒里的植物）；z 向上，0 = 小鸟底面。
  小鸟面朝植物、背对人：摄像头在胸口往下 35° 拍整株；喇叭在背上（朝人）；两侧翅膀对着板上两个麦克风。

尺寸来源：
  - 板子 37×37mm，孔距 32.6，孔中心离板边 2.2，圆角 R2.25：docs/purchase/datasheet/ESP32-S3-CAM-size.jpg（官方图）
  - MIC1/MIC2 离板底约 20mm、离左右边约 1.5mm；BOOT / PWR 键离左右边约 7.4mm、离底约 1.6mm；
    摄像头排线座在正面中间、离底约 10mm：按官方尺寸图量的（比例 12.84 px/mm），到货用卡尺核对
  - 喇叭：开发板配套的 2.5cm 方形喇叭（2026-12-24 人定，实测会响）；厚 4–5（人量），出声面、引线位置待看
  - OV5640 摄像头模组：官方只写镜头 4.1mm F2.8、对角 68°，没写外形——按常见 24 针 DVP 模组估 10×10×7（含镜座），
    排线按 ≥ 20mm 估。**到货实测**后改 CAM_* 再运行
  - 正面元件高 2.5（估）；背面 6（2026-12-24 人量，插着喇叭插头）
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
LIP, CLR = 4.5, 0.3             # 止口 3 → 4.5（2026-12-24）：要插得下锁壳的插销

# ---- 板子（竖着放，正面朝 +y）----
B = 37.0
B_Z0 = 10.0                    # 板子下边离小鸟底面
B_ZC = B_Z0 + B / 2
B_Y = 4.5                      # 板子正面 y；背面 y = B_Y - 1.6（2026-12-24 往前挪 4.5：摄像头排线只有 1cm，镜头要靠近胸口）
HOLE = 32.6 / 2
FRONT_COMP, BACK_COMP = 2.5, 6.0   # 背面 6 = 插着喇叭插头的高度（2026-12-24 人量）；正面 2.5 是估的
MIC = dict(z=B_Z0 + 20.0, x=B / 2 - 1.5)
BTN = dict(x=B / 2 - 7.4, z=B_Z0 + 1.6)

# ---- 摄像头 ----
CAM_TILT = 55.0                # 向下（2026-12-17 由 35° 改：cad/camera_view.py 算出 35° 正对顶板 / 灯板，55° 对着整株中间）
PERCH_EXT = 62.0               # 2026-12-17 树枝加长 50mm：小鸟离前门远一些，视线不用那么陡就能从顶板前沿下面看进箱子
PERCH_B = 33.0                 # 小鸟底面比顶板上面高多少（2026-12-24 由 14 加高：直头 Type-C 要竖着放；同时 PERCH_EXT 50 → 62，视线才不被顶板前沿挡）
PERCH_D = 42.0                 # 树桩总高：底面比顶板上面低 9，离前门上沿（低 12）还有 3
SLOT_W, SLOT_H = 6.0, 8.0      # 树枝底面的线槽
PLUG = (12.5, 7.8, 38.0)       # 直头 Type-C 插头 宽 厚 长（2026-12-24 人量）；38 按不含金属头算，最保守
PERCH_SIDE = 50.0              # 2026-12-17 树枝从小鸟右边绕：横出 50mm 再往后，让开镜头视线
# 2026-12-24 人拍照（photo/鸟开发板正面、侧面），按尺子和板宽 37 换算，误差约 ±0.5：
CAM_W = 9.0                    # 模组方块（照片 8.5–9.0，人量不超过 10）
CAM_BASE = 2.6                 # 方块厚
CAM_L = 7.5                    # 从模组背面到镜头最前面
CAM_BARREL = 8.0               # 镜头筒直径
FPC_OUT_Z = B_Z0 + 13.3        # 排线从插座朝上（离开 USB 的方向）出来，插座口离板底 13.3
FPC_STIFF = 1.9                # 插座外面还有 1.9 是硬的黑色加强片，不能弯
FPC_FLEX = 8.4                 # 能弯的长度
FPC_H = 1.5                    # 排线离板面（估）
FOV_HALF = 34.0                # 对角视场 68° 的一半（微雪官方资料）
TAPE = 0.5                     # 模组背面双面胶厚度
CLIP_T = 1.8                   # 摄像头支架壁厚
EAR_T = 2.0                    # 支架耳朵厚（夹在板子和前壳上面两根柱子之间）

# ---- 喇叭：开发板配套的方形喇叭（2026-12-24 人定，原来是 3020）----
SPK_REAL = (25.0, 25.0, 5.0)     # 宽、高 = 人说 2.5cm 正方形；厚 4–5（2026-12-24 人量），按 5 留，薄的地方点热熔胶
SPK_GAP = 0.6                    # 槽比喇叭总共大多少（宽、高）
SPK_W, SPK_H, SPK_T = SPK_REAL[0] + SPK_GAP, SPK_REAL[1] + SPK_GAP, SPK_REAL[2] + 1.0
SPK_Y0 = -8.1                    # 喇叭前面（朝板子）；板子往前挪以后，中间多出 4.5 走线
SPK_ZC = B_ZC

# ---- 其它 ----
TYPEC = dict(y=B_Y - 3.2, w=16.0, d=13.0)   # 底面 Type-C 插头孔（2026-12-24 人要求开大 3：原来 13×10；直头 12.5×7.8 放得下）
PEGS = [(-11.5, 0.0), (11.5, 0.0)]       # 底面定位销（插进支架）
SCREW_FLOOR = (0.0, -13.0)             # 底面 M3 自攻螺丝（从支架下面拧上来）
# 2026-12-24 人只有普通 M2 机螺丝（没有自攻）→ 孔从 1.7 放大到 1.9，M2 直接拧进塑料；锁前后壳用 1.75 耗材剪一段当插销，或短的 M2
PIN_D = 1.9                            # M2 机螺丝直接拧、1.75 耗材直接插（打出来会缩一点，正好紧）
SHELL_PINS = [(s, z) for s in (-1, 1) for z in (14.0, 50.0)]   # 锁前后壳的 4 个插销：左右两侧，一低一高
PIN_Y = SPLIT_Y - 2.3                  # 插销在止口中间


def ellipsoid(a, c=C):
    s = cq.Solid.makeSphere(1.0, angleDegrees1=-90, angleDegrees2=90, angleDegrees3=360)
    s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), -45)   # 球面接缝转到右后方没有孔的地方：原来在正右侧，压在插销孔上，布尔运算会算错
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
    """镜头方向 d、模组背面中心 Q、镜头最前面中心 P。
    排线从插座朝上出来，先直 FPC_STIFF，再用 FPC_FLEX 这么长弯一个圆弧转 CAM_TILT 度，正好接到模组下边。"""
    t = math.radians(CAM_TILT)
    d = (0.0, math.cos(t), -math.sin(t))
    u = (0.0, math.sin(t), math.cos(t))                 # 模组平面里“朝上”的方向（排线进来的方向）
    R = FPC_FLEX / t                                    # 弯曲半径
    ey, ez = B_Y + FPC_H + R * (1 - math.cos(t)), FPC_OUT_Z + FPC_STIFF + R * math.sin(t)
    Q = (0.0, ey + u[1] * CAM_W / 2, ez + u[2] * CAM_W / 2)
    P = (0.0, Q[1] + d[1] * CAM_L, Q[2] + d[2] * CAM_L)
    return d, Q, P


def cam_local(w):
    """摄像头局部坐标（x 左右，y 沿镜头方向、0 = 模组背面，z 模组朝上）→ 小鸟坐标。"""
    _, Q, _ = cam_frame()
    return w.rotate((0, 0, 0), (1, 0, 0), -CAM_TILT).translate(Q)


def cam_cone(y0, r0, half, length):
    return cam_local(cq.Workplane().add(cq.Solid.makeCone(r0, r0 + length * math.tan(math.radians(half)), length,
                                                         cq.Vector(0, y0, 0), cq.Vector(0, 1, 0))))


def cam_clip():
    """摄像头支架（单独打印）：模组背面用双面胶粘在托板上，左、右、上三面围边定位，下面开口让排线过。
    两只耳朵夹在板子和前壳上面两根柱子之间，跟板子共用上面 2 颗 M2 螺丝——镜头和板子的相对位置固定，排线不受力。"""
    h = CAM_W / 2 + 0.2                                  # 槽每边大 0.2
    w = h + CLIP_T
    tray = blk(-w, w, -TAPE - CLIP_T, -TAPE, -h + 1.5, w)             # 托板；下边让开排线 1.5
    walls = blk(-w, w, -TAPE - CLIP_T, 2.0, -h + 1.5, w).cut(blk(-h, h, -TAPE, 5, -20, h))
    c = cam_local(tray.union(walls))
    # 横梁：在 TF 卡座（离板面 2）上面跨过去
    bz0, bz1 = B_Z0 + 32.3, B_Z0 + 37.3
    y0, y1 = B_Y + 2.8, B_Y + 5.3
    c = c.union(blk(-13.0, 13.0, y0, y1, bz0, bz1))
    for s in (-1, 1):
        x0, x1 = sorted((s * 11.0, s * 13.0))
        c = c.union(blk(x0, x1, B_Y, y1, bz0, bz1))
        ear = cyl((s * HOLE, B_Y, B_ZC + HOLE), (0, 1, 0), 5.6, EAR_T)
        x0, x1 = sorted((s * 11.0, s * HOLE))
        c = c.union(ear).union(blk(x0, x1, B_Y, B_Y + EAR_T, bz0, bz1))
        c = c.cut(cyl((s * HOLE, B_Y - 1, B_ZC + HOLE), (0, 1, 0), 2.4, 10))
        # 侧筋：横梁和托板之间
        x0, x1 = sorted((s * h, s * w))
        loc = [cam_local(cq.Workplane().box(0.01, 0.01, 0.01).translate((0, yy, zz))).val().Center()
               for yy, zz in ((-TAPE - CLIP_T, -h + 1.5), (-TAPE - CLIP_T, w), (2.0, w), (2.0, w - 3.0))]
        pts = [(y0, bz0), (y0, bz1), (y1, bz1)] + [(v.y, v.z) for v in loc]
        pts = _hull(pts)
        rib = cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).translate((x0, 0, 0))
        c = c.union(rib)
    return c.intersect(ellipsoid(tuple(v - 0.6 for v in INNER_A)))     # 离前壳内壁至少 0.6


def _hull(pts):
    """二维凸包（逆时针）。"""
    pts = sorted(set((round(a, 4), round(z, 4)) for a, z in pts))
    def half(ps):
        o = []
        for q in ps:
            while len(o) > 1 and (o[-1][0] - o[-2][0]) * (q[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (q[0] - o[-2][0]) <= 0:
                o.pop()
            o.append(q)
        return o[:-1]
    return half(pts) + half(pts[::-1])


def petal_at(i, rad):
    """第 i 片花瓣中心的 (x, z)：离花心 rad，第 0 片朝上。"""
    a = math.radians(i * 72)
    return rad * math.sin(a), SPK_ZC + rad * math.cos(a)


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
            p = (sx * HOLE, B_Y + (EAR_T if sz > 0 else 0), B_ZC + sz * HOLE)      # 上面两根短 2：给摄像头支架的耳朵
            b = b.union(cyl(p, (0, 1, 0), 5.0, 40).intersect(inner()))
    # 喇叭套：从喇叭前面一直到后壁，后半有一圈挡边
    sz0, sz1 = SPK_ZC - SPK_H / 2, SPK_ZC + SPK_H / 2
    sleeve = blk(-SPK_W / 2 - 1.6, SPK_W / 2 + 1.6, -40, SPK_Y0, sz0 - 1.6, sz1 + 1.6).intersect(inner())
    b = b.union(sleeve)
    # 底面：M3 螺丝柱、定位销
    b = b.union(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], T), (0, 0, 1), 7.0, 5.0))
    for x, y in PEGS:
        b = b.union(cyl((x, y, 0.0), (0, 0, -1), 2.9, 3.0))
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

    # 背上的番茄花：五片鼓起的花瓣，正对喇叭（声音从花瓣里的孔出来）
    for i in range(5):
        px, pz = petal_at(i, 7.8)
        py = surf_y(px, pz, front=False)
        pt = ellipsoid((3.9, 1.7, 5.6), (0, 0, 0)).rotate((0, 0, 0), (0, 1, 0), i * 72).translate((px, py, pz))
        b = b.union(pt)

    # ---- 开孔 ----
    # 镜头孔：喇叭口，从镜头玻璃（孔径按 Ø3 算，四周再留 1）沿视场角往外张开；镜头筒前端也留 0.6 空隙
    b = b.cut(cam_cone(CAM_L - 0.3, 2.5, FOV_HALF + 2, 25))
    b = b.cut(cam_local(cyl((0, 2.0, 0), (0, 1, 0), CAM_BARREL + 1.2, CAM_L - 2.0 + 0.8)))
    # 板子安装柱的自攻孔
    for sx in (-1, 1):
        for sz in (-1, 1):
            b = b.cut(cyl((sx * HOLE, B_Y, B_ZC + sz * HOLE), (0, 1, 0), PIN_D, 7))   # 深 7，不打穿外壳
    # 麦克风孔：每边 3 条羽毛缝，中间那条穿透、正对麦克风，两边的只刻 1mm 深
    for s in (-1, 1):
        for i, y in enumerate((B_Y - 4.5, B_Y + 0.8, B_Y + 6.1)):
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
    for i in range(5):                                                  # 每片花瓣一个长孔，花心一个圆孔
        px, pz = petal_at(i, 7.3)
        slot = cq.Workplane("XZ").ellipse(1.9, 3.3).extrude(30).rotate((0, 0, 0), (0, 1, 0), i * 72)
        b = b.cut(slot.translate((px, -15, pz)))
    b = b.cut(cyl((0, -15, SPK_ZC), (0, -1, 0), 3.4, 30))
    # 底面：Type-C 插头孔、M3 螺丝孔
    b = b.cut(blk(-TYPEC["w"] / 2, TYPEC["w"] / 2, TYPEC["y"] - TYPEC["d"] / 2, TYPEC["y"] + TYPEC["d"] / 2, -1, T + 1))
    b = b.cut(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], -1), (0, 0, 1), 2.5, 7.0))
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
    # 2026-12-24：原来止口圈只有一条线挨着前壳（等于没连上）。往前壳里再伸 4mm、往壳壁里咬 0.8mm，连成一体
    root = ellipsoid(tuple(v + 0.8 for v in INNER_A)).cut(ellipsoid(a2)).intersect(blk(-50, 50, SPLIT_Y, SPLIT_Y + 4, T, 100))
    neck = ring.union(ellipsoid(INNER_A).cut(ellipsoid(a2)).intersect(blk(-50, 50, SPLIT_Y - LIP, SPLIT_Y + 4, T + 1, 100)))
    return neck.union(root)


def shell_pins(dia, length=6.0, out=1.0):
    """锁前后壳的插销：从后壳外面垂直壳面插进去，穿过后壳和前壳的止口。"""
    ps = None
    for s, z in SHELL_PINS:
        x = s * surf_x(PIN_Y, z)
        n = cq.Vector(x / A[0] ** 2, 0, (z - C[2]) / A[2] ** 2).normalized()
        c = cyl((x + n.x * out, PIN_Y, z + n.z * out), (-n.x, 0, -n.z), dia, length + out)
        ps = c if ps is None else ps.union(c)
    return ps


def halves_nopin(b):
    front = b.intersect(blk(-60, 60, SPLIT_Y, 60, -10, 110)).union(lip_ring())
    front = front.cut(cyl((0, -2, 55), (0, 0, 1), 3.2, 20))                 # 2026-12-19：番茄蒂插孔骑在分界线上，止口圈把孔边补上了 0.6 → 加完止口再挖一次
    groove = ellipsoid(tuple(v + CLR for v in INNER_A)).cut(ellipsoid(tuple(v - 1.5 - CLR for v in INNER_A))).intersect(
        blk(-50, 50, SPLIT_Y - LIP - CLR, SPLIT_Y, T + 1 - CLR, 100))
    back = b.intersect(blk(-60, 60, -80, SPLIT_Y, -10, 110)).cut(groove)
    return front, back


def halves(b):
    front, back = halves_nopin(b)
    pins = shell_pins(PIN_D)
    return front.cut(pins), back.cut(pins)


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
    """树枝支架：底座拧在顶板上，树枝从小鸟右边绕过来托住小鸟（L 形，不挡镜头，cad/camera_view.py 用真实网格查）。
    小鸟坐标里顶板上面 z = -PERCH_B、前沿 y = 50 + PERCH_EXT。
    2026-12-24 改：人用的是直头 Type-C（12.5×7.8×38），要竖着往下伸 → 树桩加高到 PERCH_D，底面开口。
    线从树桩底下转弯，按进树枝底面的开口槽里，走到顶板上；槽里左右错开的小舌头挡住线，不会掉出来。
    树桩比顶板上面低 9mm（离前门上沿还有 3mm），树枝往后慢慢抬高到顶板上。"""
    E, S, Bz, D, AY = PERCH_EXT, PERCH_SIDE, PERCH_B, PERCH_D, 0.0
    za, zb = -D + 8.0, -Bz + 8.0                                         # 树枝中线：前段低，后段在顶板上
    yk, ye = 88.0 + E - 50, 92.0 + E                                    # 抬到顶板高度的位置（顶板前沿再往前 12）、末端
    pad = cyl((0, -4, -D), (0, 0, 1), 36.0, D).faces(">Z").edges().fillet(2.0).faces("<Z").edges().chamfer(1.0)
    # 树皮：竖着的浅沟，长短不一
    for k in range(18):
        a = math.radians(k * 20 + 7)
        z0, z1 = -D + 4 + (k * 7) % 9, -4 - (k * 5) % 8
        pad = pad.cut(cyl((18.3 * math.cos(a), -4 + 18.3 * math.sin(a), z0), (0, 0, 1), 1.8, z1 - z0))
    d2 = (0.0, yk - AY, zb - za)
    n2 = math.sqrt(d2[1] ** 2 + d2[2] ** 2)
    arm = cyl((0, AY, za), (1, 0, 0), 16.0, S).union(cq.Workplane().sphere(8.0).translate((S, AY, za)))
    arm = arm.union(cyl((S, AY, za), d2, 16.0, n2)).union(cq.Workplane().sphere(8.0).translate((S, yk, zb)))
    arm = arm.union(cyl((S, yk, zb), (0, 1, 0), 16.0, ye - yk))
    zmid = za + (zb - za) * 45 / (yk - AY)
    knot = cyl((S, 45, zmid), (0.9, 0.3, 0.6), 7.0, 11).union(cyl((S, 36 + E, zb), (0.9, -0.2, 0.6), 6.0, 9))
    base = blk(S - 22, S + 22, 58 + E, ye, -Bz, -Bz + 6).edges("|Z").fillet(4)
    p = pad.union(arm).union(knot).union(base)
    # 树皮环纹
    for y in (20, 42, 64):
        zc = za + (zb - za) * (y - AY) / (yk - AY)
        p = p.cut(cyl((S, y, zc), d2, 18, 1.0).cut(cyl((S, y - 1, zc - 0.1), d2, 15.0, 3)))
    p = p.cut(cyl((S / 2 + 6, AY, za), (1, 0, 0), 18, 1.0).cut(cyl((S / 2 + 5, AY, za), (1, 0, 0), 15.0, 3)))
    # 后段树枝中线 zb = -Bz + 8：底面正好和底座齐平（原来低 2mm，会把底座顶起来，2026-12-24 发现）
    # Type-C 竖井：上下贯通
    p = p.cut(blk(-TYPEC["w"] / 2, TYPEC["w"] / 2, TYPEC["y"] - TYPEC["d"] / 2, TYPEC["y"] + TYPEC["d"] / 2, -D - 1, 1))
    # 线槽：底面开口。树桩里高一点，给线转弯
    w = SLOT_W / 2
    p = p.cut(blk(0, 19, AY - w, TYPEC["y"] + w, -D - 1, -D + 15))
    p = p.cut(blk(0, S + w, AY - w, AY + w, -D - 1, -D + SLOT_H))
    ang = math.degrees(math.atan2(d2[2], d2[1]))
    p = p.cut(blk(S - w, S + w, AY - w, AY + n2 + 1, -30 + za, za - 8 + SLOT_H).rotate((S, AY, za), (S + 1, AY, za), ang))
    p = p.cut(blk(S - w, S + w, yk - 2, ye + 1, -Bz - 1, -Bz + SLOT_H))
    # 挡线的小舌头：左右错开，留 SLOT_W - 3.2 的口
    for k, x in enumerate((24.0, 38.0)):
        y0 = AY - w - 0.5 if k % 2 else AY + w + 0.5 - 3.7
        p = p.union(blk(x, x + 4, y0, y0 + 3.7, za - 7.0, za - 5.5))
    for k, y in enumerate((18.0, 32.0, 54.0, 68.0)):
        x0 = S - w - 0.5 if k % 2 else S + w + 0.5 - 3.7
        p = p.union(blk(x0, x0 + 3.7, y, y + 4, za - 7.0, za - 5.5).rotate((S, AY, za), (S + 1, AY, za), ang))
    # 定位销孔；M3 螺丝：头落在离鸟底 9 的地方（还是用 M3×16），下面是给长螺丝刀的直孔
    for x, y in PEGS:
        p = p.cut(cyl((x, y, -4), (0, 0, 1), 3.3, 5))
    p = p.cut(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], -D - 1), (0, 0, 1), 3.4, D + 2))
    p = p.cut(cyl((SCREW_FLOOR[0], SCREW_FLOOR[1], -D - 1), (0, 0, 1), 6.5, D - 8))
    # 底座两颗木螺丝
    for x in (S - 15, S + 15):
        p = p.cut(cyl((x, 78 + E, -Bz - 1), (0, 0, 1), 4.2, 10))
        p = p.cut(cq.Workplane().add(cq.Solid.makeCone(2.1, 4.5, 2.4, cq.Vector(x, 78 + E, -Bz + 3.6), cq.Vector(0, 0, 1))))
    return p


def cable():
    """插头尾巴出来的线：转 90° 弯进树枝的槽（按线粗 4、弯曲半径 9.3 查）。"""
    z0 = B_Z0 - 0.1 - PLUG[2]
    r = z0 - (-PERCH_D + 4.6)
    path = cq.Workplane("XZ", origin=(0, 0, 0)).moveTo(0, z0).radiusArc((r, z0 - r), -r).lineTo(PERCH_SIDE - 6, z0 - r)
    return cq.Workplane("XY", origin=(0, 0, z0)).circle(2.0).sweep(path)


def dummies():
    sz0 = SPK_ZC - SPK_H / 2
    return {
        "板子（含正面元件 2.5）": (blk(-B / 2, B / 2, B_Y - 1.6, B_Y, B_Z0, B_Z0 + B).edges("|Y").fillet(2.25)
                                      .union(blk(-12.5, 12.5, B_Y, B_Y + FRONT_COMP, B_Z0, B_Z0 + 29))      # 按键、排线座
                                      .union(blk(-B / 2, B / 2, B_Y, B_Y + FRONT_COMP, B_Z0 + 6, B_Z0 + 29))  # 芯片、麦克风
                                      .union(blk(-9.5, 9.5, B_Y, B_Y + 2.2, B_Z0 + 18, B_Z0 + 34.6))),       # TF 卡座
        "板子背面元件和喇叭插头 6": blk(-B / 2 + 2, B / 2 - 2, B_Y - 1.6 - BACK_COMP, B_Y - 1.6, B_Z0 + 2, B_Z0 + B - 2),
        "方形喇叭": blk(-SPK_REAL[0] / 2, SPK_REAL[0] / 2, SPK_Y0 - SPK_REAL[2], SPK_Y0, sz0 + SPK_GAP / 2, sz0 + SPK_GAP / 2 + SPK_REAL[1]),
        "摄像头模组": cam_local(blk(-CAM_W / 2, CAM_W / 2, 0, CAM_BASE, -CAM_W / 2, CAM_W / 2).union(cyl((0, 0, 0), (0, 1, 0), CAM_BARREL, CAM_L))),
        "Type-C 直头插头": blk(-PLUG[0] / 2, PLUG[0] / 2, TYPEC["y"] - PLUG[1] / 2, TYPEC["y"] + PLUG[1] / 2, B_Z0 - 0.1 - PLUG[2], B_Z0 - 0.1),
        "插头后面的线": cable(),
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    b = body()
    front, back = halves(b)
    parts = {"bird_front": front, "bird_back": back, "beak": beak(), "eye_left": eye(-1), "eye_right": eye(1),
             "crest": crest(), "perch": perch(), "cam_clip": cam_clip()}
    problems = []
    for pn, pv in parts.items():                                        # 每个打印件必须是连在一起的一整块
        n = pv.solids().size()
        if n != 1 or not pv.val().isValid():
            problems.append(f"{pn} 有 {n} 块（应该是 1 块），或实体无效")
    dm = dummies()
    for dn, dv in dm.items():
        for pn in ("bird_front", "bird_back", "perch", "cam_clip"):
            v = parts[pn].intersect(dv).val().Volume()
            if v > 1.0:
                problems.append(f"{dn} 碰到 {pn} {v:.0f} mm³")
    names = list(dm)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if (names[i].startswith("板子") and names[j].startswith("板子")) or names[j].startswith("插头后面"):
                continue
            v = dm[names[i]].intersect(dm[names[j]]).val().Volume()
            if v > 1.0:
                problems.append(f"{names[i]} 碰到 {names[j]} {v:.0f} mm³")
    # 插销：真的穿过后壳和止口，而且不碰里面的东西
    pn_ = shell_pins(1.7, length=5.0, out=0.0)
    for nm, dv in dm.items():
        x = pn_.intersect(dv)
        if x.solids().size():
            problems.append(f"插销碰到 {nm}")
    full = halves_nopin(b)
    for nm, h in zip(("前壳止口", "后壳"), full):
        n = sum(1 for q in pn_.solids().vals() if h.intersect(cq.Workplane().add(q)).solids().size()
                and sum(k.Volume() for k in h.intersect(cq.Workplane().add(q)).solids().vals()) > 2.0)
        if n != len(SHELL_PINS):
            problems.append(f"{nm}：4 个插销里只有 {n} 个穿过它")
    # 每个插销孔挖掉的体积要和“孔穿过材料的体积”一致，左右也要一致（2026-12-24 右侧两个曾经算错）
    vol = lambda w: sum(q.Volume() for q in w.solids().vals())
    for nm, h, cutted in zip(("前壳", "后壳"), full, (front, back)):
        want = vol(h.intersect(shell_pins(PIN_D)))
        if abs((vol(h) - vol(cutted)) - want) > 3.0:
            problems.append(f"{nm} 插销孔挖掉 {vol(h) - vol(cutted):.1f} mm³，应该是 {want:.1f}")
    # 摄像头支架不碰前后壳；板子 + 支架 + 摄像头能从后面直着装进前半（一路扫过去）
    for pn in ("bird_front", "bird_back"):
        x = parts[pn].intersect(parts["cam_clip"])
        if x.solids().size() and x.val().Volume() > 0.5:
            problems.append(f"摄像头支架碰到 {pn} {x.val().Volume():.0f} mm³")
    asm_in = dm["板子（含正面元件 2.5）"].union(parts["cam_clip"]).union(dm["摄像头模组"])
    for k in range(1, 16):
        x = asm_in.translate((0, -float(k), 0)).intersect(parts["bird_front"])
        v = sum(q.Volume() for q in x.solids().vals())
        if v > 1.0:
            problems.append(f"装板子时，离到位还差 {k} mm 会碰到前半 {v:.0f} mm³")
    d, Q, P = cam_frame()
    flex_r = FPC_FLEX / math.radians(CAM_TILT)
    info = {"零件": {}, "问题": problems,
            "摄像头排线": f"能弯的 {FPC_FLEX} mm 正好转 {CAM_TILT:.0f}°，弯曲半径 {flex_r:.1f} mm；镜头最前面 (y, z) = ({P[1]:.1f}, {P[2]:.1f})",
            "镜头": [round(P[1], 2), round(P[2], 2)],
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
    # 摆好打印方向的文件：前后半分界面朝下；眼睛、喙插销朝下（支撑留在看不见的那面）
    pr = OUT / "print"
    pr.mkdir(exist_ok=True)
    X, Y = ((0, 0, 0), (1, 0, 0)), ((0, 0, 0), (0, 1, 0))
    for n, q in {"bird_back": parts["bird_back"].rotate(*X, -90), "bird_front": parts["bird_front"].rotate(*X, 90),
                 "beak": parts["beak"].rotate(*X, 102), "eye_left": parts["eye_left"].rotate(*Y, 90),
                 "eye_right": parts["eye_right"].rotate(*Y, -90), "crest": parts["crest"], "perch": parts["perch"], "cam_clip": parts["cam_clip"].rotate(*X, 180)}.items():
        vs = q.val().tessellate(0.05)[0]                                # 用网格顶点量外形：旋转后的曲面 BoundingBox 会偏大
        q = q.translate((-(min(v.x for v in vs) + max(v.x for v in vs)) / 2, -(min(v.y for v in vs) + max(v.y for v in vs)) / 2, -min(v.z for v in vs)))
        cq.exporters.export(q, str(pr / f"{n}.stl"), tolerance=0.03, angularTolerance=0.1)
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if not k.startswith("内部")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
