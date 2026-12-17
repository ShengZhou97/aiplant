"""灯板吊架（3D 打印，PETG / ASA，打 4 个）：把 200×200×3 铝板（下面拧着 LED 灯板）挂在顶板下面 15mm。

运行：.venv/Scripts/python.exe cad/parts/lamp_hanger.py
输出：cad/out/lamp_hanger/lamp_hanger.stl（一个，打印 4 个）、lamp_hanger.step

形状（侧面看是一个 Z）：
- 上面的翼板：贴着顶板底面，2 颗 ST3.5×12 木螺丝从下往上拧进顶板（翼板 5mm 厚 → 进木头 7mm，12mm 顶板不会被拧穿）
- 竖板：高 = 铝板上面的空隙 15mm
- 下面的托片：伸到铝板上面 12mm，压着铝板；M3×10 螺丝从铝板下面穿上来，拧进托片顶面六角槽里的 M3 螺母
装法（看 docs/assembly.md 第 9 步）：顶板翻过来放桌上，先拧吊架，再把铝板放上托片拧 M3，最后整块顶板装回去。

坐标：x 垂直于铝板边，0 = 铝板边，往外（往箱壁）为正；y 沿铝板边，居中；z 向上，0 = 铝板上表面。单位 mm。
尺寸全部来自 cad/params.json 的 lamp.plate.hanger，改参数再运行即可。

打印：侧面（Z 形轮廓）朝下平放，这样受力方向和层线平行、最结实；不要 PLA（铝板会到约 50°C）。
"""
from __future__ import annotations

import json
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
P = json.loads((ROOT / "cad/params.json").read_text(encoding="utf-8"))
LP = P["lamp"]["plate"]
H = LP["hanger"]
OUT = ROOT / "cad/out/lamp_hanger"

GAP = LP["air_gap"]                       # 铝板上表面到顶板底面
W = H["w"]
X_IN = -(H["tab_in"] - H["gap"])          # 托片伸进铝板的最里端
X_WEB0, X_WEB1 = H["gap"], H["gap"] + H["web_t"]
X_OUT = X_WEB1 + H["flange_out"]


def hanger() -> cq.Workplane:
    tab = cq.Workplane("XY").box(X_WEB1 - X_IN, W, H["tab_t"], centered=(False, True, False)).translate((X_IN, 0, 0))
    web = cq.Workplane("XY").box(H["web_t"], W, GAP, centered=(False, True, False)).translate((X_WEB0, 0, 0))
    flange = (cq.Workplane("XY").box(X_OUT - X_WEB0, W, H["flange_t"], centered=(False, True, False))
              .translate((X_WEB0, 0, GAP - H["flange_t"])))
    # 竖板和翼板之间加一条三角筋（在两颗木螺丝中间）
    rib = (cq.Workplane("XZ").polyline([(X_WEB1, GAP - H["flange_t"]), (X_WEB1 + 8, GAP - H["flange_t"]),
                                        (X_WEB1, GAP - H["flange_t"] - 8)]).close().extrude(2).translate((0, 1, 0)))
    body = tab.union(web).union(flange).union(rib)
    # 木螺丝孔（翼板中间，沿边方向间距 wood_screw_pitch）
    sx = (X_WEB1 + X_OUT) / 2
    k = H["wood_screw_pitch"] / 2
    for y in (-k, k):
        body = body.cut(cq.Workplane("XY").circle(H["wood_screw_d"] / 2).extrude(GAP + 2)
                        .translate((sx, y, -1)))
    # M3 孔 + 托片顶面的六角螺母槽
    mx = -H["hole_in_from_edge"]
    body = body.cut(cq.Workplane("XY").circle(3.4 / 2).extrude(H["tab_t"] + 2).translate((mx, 0, -1)))
    body = body.cut(cq.Workplane("XY").polygon(6, H["nut_af"] / 0.866025).extrude(H["nut_h"] + 0.1)
                    .translate((mx, 0, H["tab_t"] - H["nut_h"])))
    return body


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    part = hanger()
    cq.exporters.export(part, str(OUT / "lamp_hanger.stl"))
    cq.exporters.export(part, str(OUT / "lamp_hanger.step"))
    bb = part.val().BoundingBox()
    print(f"✅ 灯板吊架：{bb.xlen:.1f} × {bb.ylen:.1f} × {bb.zlen:.1f} mm → {OUT.relative_to(ROOT)}（打印 4 个）")


if __name__ == "__main__":
    main()
