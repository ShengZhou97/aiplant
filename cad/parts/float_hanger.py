"""两个浮球的吊架 + 防根罩（3D 打印，PETG 黑色）。

运行：.venv/Scripts/python.exe cad/parts/float_hanger.py
输出：cad/out/float_hanger/guard.stl、ladder.stl、float_hanger.step（装配，含两个浮球的示意）

两个零件：
1. 防根罩 guard：方管，从水箱盖的方孔插下去，上沿翻边压在盖子上。壁和底开 2mm 缝：
   水能进出，根和藻团挤不进去，浮球不会被缠住卡死。
2. 吊架 ladder：一块盖板 + 一根竖板 + 两个托板。浮球的 M8 螺纹从托板下面穿上来、上面拧螺母。
   在桌上把浮球装好，再整个放进防根罩里；盖板压在罩的翻边上，同时挡光。
两件用 2 颗 M3 不锈钢螺丝穿过翻边和水箱盖固定（螺丝和螺母都在水面以上）。

坐标：原点 = 水箱盖上表面、罩的中心；z 向上为正（往下是负数）。单位 mm。
高度全部由 cad/params.json 算出来，改参数再运行即可。
"""
from __future__ import annotations

import json
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
P = json.loads((ROOT / "cad/params.json").read_text(encoding="utf-8"))
R, F = P["reservoir"], P["float_hanger"]
FL = F["float"]
OUT = ROOT / "cad/out/float_hanger"

LID_T = R["lid_t"]
LIQ_BELOW_LID = R["h"] - 3 - R["fill_h"]          # 满水液面在盖子底面下多少（和 layout.py 一致：水面 = 箱底 + 3 + fill_h）
DEPTH = R["h"] + LID_T                             # 盖子上表面到箱底
W_IN, D_IN, WALL = F["inner_w"], F["inner_d"], F["wall"]
W_OUT, D_OUT = W_IN + 2 * WALL, D_IN + 2 * WALL
FLANGE = (W_OUT + 18, D_OUT + 10, 3.0)            # 翻边：长、宽、厚
SCREW_X = W_OUT / 2 + 4.5                          # M3 孔中心
T = F["tab_t"]                                     # 托板厚
GAP = 0.4                                          # 吊架和罩之间的间隙

# 开关动作点：液面在托板下表面以下 sw_offset 时开关动作
z_high_mount = -(LID_T + LIQ_BELOW_LID) + F["sw_offset"]           # 高水位托板下表面
z_low_level = -DEPTH + F["low_level_above_bottom"]                  # 低水位报警液面
z_low_mount = z_low_level + F["sw_offset"]
z_guard_bottom = z_low_mount - FL["p"] - 8                          # 罩底：比低水位浮球最低点再低 8mm
assert z_guard_bottom > -DEPTH + 30, "罩底离箱底太近（水箱上大下小，留余量）"
X_HIGH, X_LOW = -F["float_pitch"] / 2, F["float_pitch"] / 2


def slab(x0, x1, y0, y1, z0, z1):
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def guard():
    fw, fd, ft = FLANGE
    body = slab(-W_OUT / 2, W_OUT / 2, -D_OUT / 2, D_OUT / 2, z_guard_bottom, 0)
    body = body.cut(slab(-W_IN / 2, W_IN / 2, -D_IN / 2, D_IN / 2, z_guard_bottom + 2, 1))   # 底板 2mm
    body = body.union(slab(-fw / 2, fw / 2, -fd / 2, fd / 2, 0, ft)
                      .cut(slab(-W_IN / 2, W_IN / 2, -D_IN / 2, D_IN / 2, -1, ft + 1)))
    for sx in (-SCREW_X, SCREW_X):
        body = body.cut(cq.Workplane("XY").circle(1.7).extrude(ft + 2).translate((sx, 0, -1)))
    # 壁上竖缝 2mm 宽：盖子下 15mm 开始，分段，每段 22mm 长、段间留 6mm 筋
    bands, z = [], -LID_T - 15
    while z - 22 > z_guard_bottom + 6:
        bands.append((z - 22, z)); z -= 28
    for z0, z1 in bands:
        for x in range(-20, 21, 5):        # 长壁（±y 面）
            body = body.cut(slab(x - 1, x + 1, -D_OUT / 2 - 1, D_OUT / 2 + 1, z0, z1))
        for y in range(-10, 11, 5):        # 短壁（±x 面）
            body = body.cut(slab(-W_OUT / 2 - 1, W_OUT / 2 + 1, y - 1, y + 1, z0, z1))
    for x in range(-20, 21, 5):            # 底板缝
        body = body.cut(slab(x - 1, x + 1, -D_IN / 2 + 3, D_IN / 2 - 3, z_guard_bottom - 1, z_guard_bottom + 3))
    return body


def ladder():
    fw, fd, ft = FLANGE
    wi, di = W_IN - 2 * GAP, D_IN - 2 * GAP
    cover = slab(-fw / 2, fw / 2, -fd / 2, fd / 2, ft, ft + F["cap_t"])
    for sx in (-SCREW_X, SCREW_X):
        cover = cover.cut(cq.Workplane("XY").circle(1.7).extrude(20).translate((sx, 0, 0)))
    cover = cover.cut(slab(-8, 8, -4, 4, 0, 20))                    # 两根浮球线出口（也给水面上方通气）
    spine_y0 = di / 2 - T
    spine = slab(-wi / 2, wi / 2, spine_y0, di / 2, z_low_mount, ft)
    plug = slab(-wi / 2, wi / 2, -di / 2, di / 2, ft - 6, ft)      # 插进罩口 6mm 的定位块，挡光
    plug = plug.cut(slab(-8, 8, -4, 4, -10, 20))
    body = cover.union(spine).union(plug)
    for xc, zm in ((X_HIGH, z_high_mount), (X_LOW, z_low_mount)):
        x0, x1 = (-wi / 2, -0.5) if xc < 0 else (0.5, wi / 2)
        shelf = slab(x0, x1, -di / 2, di / 2, zm, zm + T)
        shelf = shelf.cut(cq.Workplane("XY").circle(4.25).extrude(T + 2).translate((xc, 0, zm - 1)))
        body = body.union(shelf)
    # 线槽：低水位浮球的线从高托板旁边过（高托板只占左半边，不用开槽）
    return body


def float_dummy(xc, zm):
    """浮球示意（2026-12-18 实物）：螺纹 + 螺母在托板上方；六角身子、杆、浮子在下方。浮子画成上下能走的整段（卡圈 → 六角），查碰撞用。"""
    thread = cq.Workplane("XY").circle(4).extrude(FL["thread_len"]).translate((xc, 0, zm))
    stem = cq.Workplane("XY").circle(3.5).extrude(FL["p"]).translate((xc, 0, zm - FL["p"]))
    ball = cq.Workplane("XY").circle(FL["float_d"] / 2).extrude(FL["float_h"]).translate((xc, 0, zm - FL["rest_bottom"]))   # 不进水时落在卡圈上
    nut = cq.Workplane("XY").polygon(6, FL["nut_af"] / 0.866).extrude(FL["nut_t"]).translate((xc, 0, zm + T))
    hexb = cq.Workplane("XY").polygon(6, 13.3).extrude(5).translate((xc, 0, zm - 5))
    sweep = cq.Workplane("XY").circle(FL["float_d"] / 2 + 0.5).extrude(FL["rest_bottom"] - 5).translate((xc, 0, zm - FL["rest_bottom"]))
    return thread.union(stem).union(ball).union(nut).union(hexb).union(sweep)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    g, l = guard(), ladder()
    # 打印方向：罩翻边朝下放；吊架盖板朝下放（托板需要支撑，切片软件自动加树状支撑）
    cq.exporters.export(g.mirror("XY"), str(OUT / "guard.stl"))
    cq.exporters.export(l.mirror("XY"), str(OUT / "ladder.stl"))
    asm = cq.Assembly(name="float_hanger")
    asm.add(g, name="防根罩", color=cq.Color(0.95, 0.95, 0.9, 0.5))
    asm.add(l, name="吊架", color=cq.Color(0.9, 0.9, 0.85))
    asm.add(float_dummy(X_HIGH, z_high_mount), name="高水位浮球_常闭", color=cq.Color(1, 0.3, 0.3))
    asm.add(float_dummy(X_LOW, z_low_mount), name="低水位浮球_常开", color=cq.Color(1, 0.85, 0.3))
    asm.save(str(OUT / "float_hanger.step"))
    info = {
        "外形": {"罩外 长×宽": [round(W_OUT, 1), round(D_OUT, 1)], "翻边": FLANGE,
                 "盖子开方孔": [round(W_OUT + 0.6, 1), round(D_OUT + 0.6, 1)], "罩伸到盖子上表面以下": round(-z_guard_bottom, 1)},
        "高水位托板下表面（盖子上表面以下）": round(-z_high_mount, 1),
        "低水位托板下表面（盖子上表面以下）": round(-z_low_mount, 1),
        "罩底离箱底": round(DEPTH + z_guard_bottom, 1),
        "体积 cm3": {"guard": round(g.val().Volume() / 1000, 1), "ladder": round(l.val().Volume() / 1000, 1)},
    }
    probs = []
    if FL["thread_len"] - T < FL["nut_t"]:
        probs.append(f"螺纹不够：牙长 {FL['thread_len']} − 托板 {T} < 螺母厚 {FL['nut_t']}")
    for nm, (x, z) in {"高水位浮球": (X_HIGH, z_high_mount), "低水位浮球": (X_LOW, z_low_mount)}.items():
        d = float_dummy(x, z)
        for pn, part in (("防根罩", g), ("吊架", l)):
            v = d.intersect(part).val().Volume() if d.intersect(part).vals() else 0
            if v > 1:
                probs.append(f"{nm}（含浮子上下行程、螺母）碰到{pn} {v:.0f} mm³")
    fa, fb = float_dummy(X_HIGH, z_high_mount), float_dummy(X_LOW, z_low_mount)
    v = fa.intersect(fb).val().Volume() if fa.intersect(fb).vals() else 0
    if v > 1:
        probs.append(f"两个浮球互相碰 {v:.0f} mm³")
    info["问题"] = probs
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
