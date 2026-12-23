"""支撑杆杆套（3D 打印 PETG，2 件）：上面的杆套 + 下面的垫圈把 1.1mm 薄盖夹在中间，Ø3 支撑杆从两件中间紧紧穿过，杆底顶在桶底。

运行：.venv/Scripts/python.exe cad/parts/stake_collar.py
输出：cad/out/stake_collar/collar.stl、washer.stl、info.json

为什么要它（2026-12-19 人问“支撑杆如何固定”，人选 B）：原来只是杆插过盖子 Ø4 孔、杆底顶在桶底——盖子只有 1.1、孔比杆大 1，
杆底在光滑桶底上会滑，杆会以盖子为支点歪。杆套 20 高的套筒让杆歪不了；下面垫圈从下往上顶住盖子，杆受侧力时由盖子扛，
不只是靠杆套圆盘的摩擦；杆底顶在桶底，顺便从中间撑住薄盖（定植杯在旁边压着它）。
为什么不用胶：盖子是 PP，鱼缸硅胶粘 PP 不牢；用两件夹住更可靠，拆下来洗盖子也方便。

局部坐标：原点 = 支撑杆轴线、水箱盖上表面；+y = 往后（离开定植杯）。
- 杆套：圆盘 Ø28×2，圆心比杆往后偏 7（前边离杆 7，正好离定植杯杯沿 Ø60 留 1mm）；套筒 Ø9 高出圆盘 20；杆孔 BORE 通孔。
- 垫圈：Ø20×2，贴在盖子下面（杯身约 Ø46 在它前面，离开 ≥ 4）；杆孔 BORE。
- BORE 3.2：家用 FDM 打出来的孔一般小 0.1–0.2，实际约 3.0–3.1，套在 Ø3 杆上是紧配，推得动、不会自己滑。
打印：两件都是圆盘贴床正放，不要支撑，PETG。
"""
from __future__ import annotations

from print_common import P, cyl_z, export

SK = P["plant_stake"]
CUP = P["net_cup"]
LID_T = P["reservoir"]["lid_t"]
BORE = 3.2
FL_D, FL_T, FL_DY = 28.0, 2.0, 7.0
SL_D, SL_H = 9.0, 20.0
WA_D, WA_T = 20.0, 2.0


def collar():
    c = cyl_z(0, FL_DY, 0, FL_D, FL_T).union(cyl_z(0, 0, 0, SL_D, FL_T + SL_H))
    return c.cut(cyl_z(0, 0, -1, BORE, FL_T + SL_H + 2))


def washer():
    return cyl_z(0, 0, -LID_T - WA_T, WA_D, WA_T).cut(cyl_z(0, 0, -LID_T - WA_T - 1, BORE, WA_T + 2))


def main() -> None:
    off = SK["offset"]                                   # 杆离定植杯中心（杯在 -y 方向）
    dummies = {
        "支撑杆 Ø3": cyl_z(0, 0, -190, SK["d"], 400),
        "水箱盖": cyl_z(0, 0, -LID_T, 60, LID_T).cut(cyl_z(0, 0, -LID_T - 1, SK["d"] + 1, LID_T + 2)),
        "定植杯杯沿": cyl_z(0, -off, 0, CUP["rim_d"], 3),
        "定植杯杯身": cyl_z(0, -off, -CUP["h"], 46, CUP["h"] - LID_T),
    }
    export("stake_collar", {"collar": collar(), "washer": washer()}, dummies,
           extra={"打印": "杆套 1 个 + 垫圈 1 个，PETG，圆盘贴床，不要支撑",
                  "杆孔": f"Ø{BORE}（家用打印机打出来约 3.0–3.1，紧配 Ø3 杆；太紧用 Ø3 钻头手转一下，太松在杆上缠一圈胶带）",
                  "杆套前边离杯沿": f"{off - FL_DY - CUP['rim_d'] / 2:.1f} mm"})


if __name__ == "__main__":
    main()
