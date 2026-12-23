"""箱内传感器遮光罩（3D 打印 PETG 白色）：装 AHT20 温湿度 + MH-Z19C CO₂ 两个模块，吊在顶板下的信号线上。

运行：.venv/Scripts/python.exe cad/parts/sensor_shade.py → cad/out/sensor_shade/shade.stl
局部坐标：原点 = 罩子底面中心；x 往右（靠右侧板）、y 往后、z 往上。
- 顶面实心挡住灯的直射（灯在正上方），四面百叶缝让空气流过；底面敞开。
- 中间一块立板，两个模块用 VHB 小块各贴一面——不靠模块孔位，所以只要模块装得下就行。
- 信号线（实测 Ø6.3）从顶面 Ø6.9 孔进来（在右边 x=+14，正对吊线孔），旁边两个扎带孔：扎带把线捆在顶面上，罩子的重量挂在扎带上，不拉焊点。
打印：倒放（顶面贴床），百叶缝是 40mm 以内的桥接，不用支撑。
模块尺寸是占位数（params.json prints.sensor_shade.module_max），到货量了改，程序查装不装得下。
"""
from __future__ import annotations

from print_common import P, blk, cyl_z, export

S = P["prints"]["sensor_shade"]
IN, WL, H = S["inner"], S["wall"], S["h"]
O = IN / 2 + WL
CABLE_X = 14.0


def shade():
    s = blk(-O, O, -O, O, 0, H).cut(blk(-IN / 2, IN / 2, -IN / 2, IN / 2, -1, H - WL))
    s = s.union(blk(-S["plate_t"] / 2, S["plate_t"] / 2, -IN / 2 - 0.1, IN / 2 + 0.1, 6, H - WL + 0.1))
    z = 6
    while z + S["slot_h"] <= H - WL - 4:
        for a in (-1, 1):
            s = s.cut(blk(-16, 16, a * IN / 2 - (WL + 1 if a < 0 else -0.0) - (0 if a < 0 else 0), a * IN / 2 + (WL + 1 if a > 0 else 0), z, z + S["slot_h"]))
            s = s.cut(blk(a * IN / 2 - (WL + 1 if a < 0 else 0), a * IN / 2 + (WL + 1 if a > 0 else 0), -16, 16, z, z + S["slot_h"]))
        z += S["slot_pitch"]
    s = s.cut(cyl_z(CABLE_X, 0, H - WL - 1, S.get("cable_hole", 5), WL + 2))
    for y in (-6, 6):
        s = s.cut(blk(CABLE_X - 2, CABLE_X + 2, y - 0.9, y + 0.9, H - WL - 1, H + 1))
    return s


def main() -> None:
    side = IN / 2 - S["plate_t"] / 2          # 立板到侧壁的深度
    fit = {}
    for n, d in S["module_max"].items():
        a, b, c = sorted(d)                   # 最薄的朝立板外，另外两边要放进 IN × (H - 8)
        fit[n] = a <= side - 2 and b <= IN - 2 and c <= H - 10
    dummies = {f"{n}（占位）": blk(S["plate_t"] / 2 + 0.2 if i == 0 else -S["plate_t"] / 2 - 0.2 - sorted(d)[0],
                                 S["plate_t"] / 2 + 0.2 + sorted(d)[0] if i == 0 else -S["plate_t"] / 2 - 0.2,
                                 -sorted(d)[2] / 2, sorted(d)[2] / 2, 12, 12 + sorted(d)[1])
               for i, (n, d) in enumerate(S["module_max"].items())}
    info = export("sensor_shade", {"shade": shade()}, dummies,
                  {"模块装得下": fit, "装法": "模块背面贴 VHB 小块，一面一个贴在立板上 → 线从顶面孔穿出 → 扎带穿两个扎带孔把线捆在顶面"})
    if not all(fit.values()):
        print(f"❌ 模块装不下：{fit}")


if __name__ == "__main__":
    main()
