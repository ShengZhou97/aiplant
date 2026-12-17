"""振动马达夹子（3D 打印 PETG）：套在 Ø3 不锈钢支撑杆顶上，扁平振动马达背胶贴在顶面。

运行：.venv/Scripts/python.exe cad/parts/motor_clip.py → cad/out/motor_clip/clip.stl
局部坐标：原点 = 支撑杆轴线、夹子底面；z 往上。
- 杆孔 Ø3.15 深 12（杆顶顶到孔底），滴一点鱼缸硅胶固定，要拆时拧一下就下来。
- 顶面 Ø10.4 浅坑 1.5mm 放马达（LCM1027 = Ø10×2.7），侧面一条线槽让马达线顺着杆下来。
- 振动从夹子传到杆，再传到绑在杆上的主茎：人不在时帮花授粉。
打印：正放（杆孔朝下），不用支撑。
"""
from __future__ import annotations

from print_common import P, blk, cyl_z, export

M = P["prints"]["motor_clip"]


def clip():
    h = M["h"]
    c = cyl_z(0, 0, 0, M["d"], h).cut(cyl_z(0, 0, -1, M["bore"], M["bore_depth"] + 1))
    c = c.cut(cyl_z(0, 0, h - M["pocket"], M["motor_d"] + 0.4, M["pocket"] + 1))
    return c.cut(blk(-0.75, 0.75, 0, M["d"] / 2 + 1, h - M["pocket"] - 1, h + 1))   # 线槽


def main() -> None:
    h = M["h"]
    export("motor_clip", {"clip": clip()},
           {"支撑杆 Ø3": cyl_z(0, 0, -50, 3, 50 + M["bore_depth"]),
            "振动马达 Ø10×2.7": cyl_z(0, 0, h - M["pocket"], M["motor_d"], M["motor_t"])})


if __name__ == "__main__":
    main()
