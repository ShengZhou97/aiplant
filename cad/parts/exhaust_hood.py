"""排气扇罩（3D 打印 PETG / ASA，三件：主体 + 顶盖 + 单向挡板）：罩在顶板后左角的 40mm 排气风扇上。

运行：.venv/Scripts/python.exe cad/parts/exhaust_hood.py → cad/out/exhaust_hood/{body,lid,flap}.stl
局部坐标：原点 = 罩子底面外框的前左角（落在顶板上面），x 往右、y 往后（顶板后沿）、z 往上。
- 风扇 40×40×10 放在顶板上盖住 Ø35 孔，罩子主体套住风扇，里面的台阶压住风扇上沿（风扇不用螺丝）。
- 台阶下面是 45° 斜面（直立打印不用支撑），台阶上开 Ø35 出风口。
- 挡板铰在后边：两根销子落在侧壁的竖槽里，顶盖伸下来的两根小柱压住销子不让它跳出来。
  风扇转：风把挡板吹开，从前、左、右三面的百叶缝出去；风扇停：挡板靠自重落下盖住出风口，箱子密封。
- 固定：前、右两片翼板（朝顶板里面）各 1 颗 ST3.5×12 木螺丝，穿 4 进 8，不穿透 12mm 顶板。
  后、左两边离顶板边只有 3.5mm，放不下翼板。
- 风扇线从 Ø35 孔直接下到箱子里，顶上看不到线。
打印：主体正放；顶盖倒放（顶面贴床）；挡板平放。
"""
from __future__ import annotations

import cadquery as cq

from print_common import P, blk, cyl_z, export

E = P["prints"]["exhaust_hood"]
O, WL = E["out"], E["wall"]
I0, I1 = WL, O - WL                       # 里面
C = O / 2
FAN_Z1 = E["fan_h"]
LZ0 = FAN_Z1 + 0.2                        # 台阶底
LZ1 = LZ0 + 4                             # 台阶顶（挡板坐在这里）
BH, LT = E["body_h"], E["lid_t"]
FL = 37.0                                 # 挡板边长（盖住 Ø35，搭在台阶上 1mm）
F0, F1 = C - FL / 2, C + FL / 2
PIN_Y = F1 - E["pin_d"] / 2
PIN_Z = LZ1 + E["pin_d"] / 2
POCK = (PIN_Y - 1.5, PIN_Y + 1.5)         # 销子竖槽（y 范围）


def body() -> cq.Workplane:
    b = blk(0, O, 0, O, 0, BH).cut(blk(I0, I1, I0, I1, -1, BH + 1))
    ledge = blk(I0 - 0.05, I1 + 0.05, I0 - 0.05, I1 + 0.05, LZ0, LZ1)
    funnel = (cq.Workplane().workplane(offset=LZ0 - 0.01).center(C, C).rect(I1 - I0 + 0.2, I1 - I0 + 0.2)
              .workplane(offset=LZ1 - LZ0 + 0.02).rect(I1 - I0 - 8, I1 - I0 - 8).loft())
    ledge = ledge.cut(funnel).cut(cyl_z(C, C, LZ0 - 1, E["ledge_hole"], 7))
    b = b.union(ledge)
    # 翼板：前（y<0）、右（x>O）
    tw, tl, tt = E["tab_w"], E["tab_l"], E["tab_t"]
    b = b.union(blk(C - tw / 2, C + tw / 2, -tl, 0.5, 0, tt)).union(blk(O - 0.5, O + tl, C - tw / 2, C + tw / 2, 0, tt))
    b = b.cut(cyl_z(C, -tl / 2, -1, E["screw_hole"], tt + 2)).cut(cyl_z(O + tl / 2, C, -1, E["screw_hole"], tt + 2))
    # 销子竖槽（左右侧壁内面，从台阶顶一直开到上口）
    for x0, x1 in ((I0 - 2.2, I0 + 0.1), (I1 - 0.1, I1 + 2.2)):
        b = b.cut(blk(x0, x1, POCK[0], POCK[1], LZ1, BH + 1))
    # 百叶缝：前、左、右三面（后面朝顶板后沿、也让开销子槽）
    z = LZ1 + 2
    while z + E["slot_h"] <= BH - 5:
        b = b.cut(blk(8, O - 8, -1, I0 + 1, z, z + E["slot_h"]))
        for x0, x1 in ((-1, I0 + 1), (I1 - 1, O + 1)):
            b = b.cut(blk(x0, x1, 8, POCK[0] - 3, z, z + E["slot_h"]))
        z += E["slot_pitch"]
    return b


def lid() -> cq.Workplane:
    l = blk(0, O, 0, O, BH, BH + LT)
    l = l.union(blk(I0 + 0.2, I1 - 0.2, I0 + 0.2, I1 - 0.2, BH - 4, BH + 0.5).cut(blk(I0 + 1.7, I1 - 1.7, I0 + 1.7, I1 - 1.7, BH - 5, BH + 0.6)))
    for x0, x1 in ((I0 - 1.9, I0 - 0.3), (I1 + 0.3, I1 + 1.9)):          # 压销子的小柱
        l = l.union(blk(x0, x1, POCK[0] + 0.3, POCK[1] - 0.3, PIN_Z + E["pin_d"] / 2 + 0.6, BH + 0.5))
    return l


def flap() -> cq.Workplane:
    f = blk(F0, F1, F0, F1, LZ1, LZ1 + E["flap_t"])
    def pin(x0, x1):
        return cq.Workplane("YZ").center(PIN_Y, PIN_Z).circle(E["pin_d"] / 2).extrude(x1 - x0).translate((x0, 0, 0))
    f = f.union(pin(I0 - 1.8, F0 + 0.2)).union(pin(F1 - 0.2, I1 + 1.8))
    return f


def main() -> None:
    b, l, f = body(), lid(), flap()
    fan = blk(C - 20, C + 20, C - 20, C + 20, 0, FAN_Z1)
    info = export("exhaust_hood", {"body": b, "lid": l, "flap": f},
                  {"风扇 40×40×10": fan},
                  {"装法": "风扇放顶板上盖住 Ø35 孔 → 罩主体套上、2 颗 ST3.5×12 → 挡板销子落进侧壁竖槽 → 压上顶盖"})
    for n1, a, n2, c in (("body", b, "flap", f), ("body", b, "lid", l), ("lid", l, "flap", f)):
        if a.intersect(c).vals() and abs(a.intersect(c).val().Volume()) > 0.5:
            print(f"❌ {n1} 和 {n2} 重叠")


if __name__ == "__main__":
    main()
