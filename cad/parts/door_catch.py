"""前门磁吸（3D 打印 PETG，4 件：门磁座 ×2 + 门磁杯 ×2，各嵌 1 颗 Ø8×2 钕磁铁）。门往左开，磁吸在右边上下两个角。

运行：.venv/Scripts/python.exe cad/parts/door_catch.py → cad/out/door_catch/{seat_top,seat_bottom,cup_top,cup_bottom}.stl
世界坐标（和 cad/layout.py 一样）：前门内面 y = 0，右侧板内面 x = 252.5，顶板底面 z = 612，底板上面 z = 12。
- 门磁座：方块贴在箱内右前角，右面贴侧板、上面贴顶板底（下面那个贴底板），都用 VHB；正面朝门，嵌一颗磁铁。
- 门磁杯：小圆杯 VHB 贴在门内面，杯口朝箱内，嵌一颗磁铁。门关上时两颗磁铁隔 0.5mm 对上，门贴平门框。
- 磁铁压进孔里（孔比磁铁大 0.2，压不进就用砂纸磨一下孔，松了点一滴 UV 胶 / 环氧；亚克力别用 502，会发白）。
  装之前两颗先对一下：要互相吸，不要推开。
打印：门磁座正面贴床；门磁杯底面贴床。
"""
from __future__ import annotations

from print_common import P, blk, cyl_z, export

C = P["prints"]["door_catch"]
XR, Z_TOP, Z_BOT = 252.5, P["box"]["inner_h"] + P["wood_t"], P["wood_t"]
MD = C["mag_d"] + C["fit"]
CUP_H = C["cup_base"] + C["mag_t"]
Y_CUP0 = C["vhb_t"]                                  # 杯底（贴门的那面，中间隔一层 VHB）
Y_MAG_DOOR = Y_CUP0 + CUP_H                          # 门上磁铁的吸合面
Y_SEAT = Y_MAG_DOOR + C["gap"]                       # 门磁座正面
BW, BD, BH = C["block"]


def cyl_y(x, z, y0, dia, length):
    import cadquery as cq
    return cq.Workplane("XZ").center(x, z).circle(dia / 2).extrude(-length).translate((0, y0, 0))


def seat(zc, top: bool):
    z0, z1 = (Z_TOP - BH, Z_TOP) if top else (Z_BOT, Z_BOT + BH)
    s = blk(XR - BW, XR, Y_SEAT, Y_SEAT + BD, z0, z1)
    return s.cut(cyl_y(C["mag_x"], zc, Y_SEAT - 0.1, MD, C["mag_t"] + 0.1))


def cup(zc):
    c = cyl_y(C["mag_x"], zc, Y_CUP0, C["cup_d"], CUP_H)
    return c.cut(cyl_y(C["mag_x"], zc, Y_CUP0 + C["cup_base"], MD, C["mag_t"] + 0.1))


def main() -> None:
    zt, zb = C["top_z"], C["bot_z"]
    mags = {f"磁铁{k}": cyl_y(C["mag_x"], z, y, C["mag_d"], C["mag_t"])
            for k, z, y in (("门上·上", zt, Y_CUP0 + C["cup_base"]), ("门上·下", zb, Y_CUP0 + C["cup_base"]),
                            ("座里·上", zt, Y_SEAT), ("座里·下", zb, Y_SEAT))}
    mags.update({"前门": blk(0, 255, -2.5, 0, 12, 612), "右侧板": blk(252.5, 255, 0, 255, 12, 612),
                 "顶板": blk(-5, 260, -5, 260, 612, 624), "底板": blk(0, 255, 0, 255, 0, 12)})
    export("door_catch", {"seat_top": seat(zt, True), "seat_bottom": seat(zb, False), "cup_top": cup(zt), "cup_bottom": cup(zb)}, mags,
           {"装法": "先试极性 → 磁铁压进 4 个打印件 → 门磁座贴右前角（上一个、下一个）→ 门关上，门磁杯吸在门磁座上 → 杯底贴好 VHB 撕掉离型纸，轻轻关门压住 30 秒，门上的杯子就贴在正确位置",
            "两颗磁铁间隙 mm": C["gap"]})


if __name__ == "__main__":
    main()
