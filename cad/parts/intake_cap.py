"""进气管管帽（3D 打印 PETG，两件：管帽 + 格栅盖）：进气管挂在顶板 Ø20 孔里，管帽夹一片过滤棉。

运行：.venv/Scripts/python.exe cad/parts/intake_cap.py → cad/out/intake_cap/{cap,grille}.stl
局部坐标：原点 = 进气管中心、顶板上面；z 往上。
- 进气管（亚克力 Ø20/16）上端伸出顶板 10mm，插进管帽的套筒（Ø20.3，滑配）；管帽翻边 Ø34 坐在顶板上，管子就挂住了。
  套筒松：在管子上缠一圈电工胶布。
- 套筒上面一圈台阶挡住管口，台阶上是过滤棉腔（Ø25×6）；格栅盖压下 2mm 压住过滤棉。
- 风从格栅进 → 过滤棉 → 管子 → 箱子下部。换过滤棉：拔下格栅盖。
打印：管帽翻边贴床正放；格栅盖倒放（格栅面贴床）。
"""
from __future__ import annotations

import cadquery as cq

from print_common import P, blk, cyl_z, export

C = P["prints"]["intake_cap"]
UP = C["above_board"]
BORE = C["pipe_od"] + 0.3
Z_LEDGE = UP + 1.5
Z_TOP = Z_LEDGE + C["filter_t"]
OD = C["filter_d"] + 4


def cap() -> cq.Workplane:
    c = cyl_z(0, 0, 0, C["flange_d"], C["flange_t"]).union(cyl_z(0, 0, 0.1, OD, Z_TOP - 0.1))
    c = c.cut(cyl_z(0, 0, -1, BORE, UP + 1)).cut(cyl_z(0, 0, UP - 0.1, C["pipe_id"], 2))
    return c.cut(cyl_z(0, 0, Z_LEDGE, C["filter_d"] + 0.4, C["filter_t"] + 1))


def grille() -> cq.Workplane:
    g = cyl_z(0, 0, Z_TOP, OD, 2).union(cyl_z(0, 0, Z_TOP - 2, C["filter_d"] + 0.2, 2.1)).cut(cyl_z(0, 0, Z_TOP - 2.5, C["filter_d"] - 2.6, 2.6))
    for k in range(-2, 3):
        g = g.cut(blk(k * 3.6 - 0.8, k * 3.6 + 0.8, -9, 9, Z_TOP - 1, Z_TOP + 3))
    return g


def main() -> None:
    c, g = cap(), grille()
    pipe = cyl_z(0, 0, -400, C["pipe_od"], 400 + UP)
    board = cyl_z(0, 0, -12, 60, 12).cut(cyl_z(0, 0, -13, 20, 14))
    filt = cyl_z(0, 0, Z_LEDGE, C["filter_d"], C["filter_t"] - 2)
    export("intake_cap", {"cap": c, "grille": g}, {"进气管": pipe, "顶板": board, "过滤棉（压紧后）": filt},
           {"装法": "管子从箱里往上插过顶板 Ø20 孔、露出 10mm → 套上管帽（翻边压在顶板上）→ 放过滤棉 → 压上格栅盖"})


if __name__ == "__main__":
    main()
