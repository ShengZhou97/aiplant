"""排气扇罩（3D 打印 PETG / ASA，四件：主体 + 顶盖 + 单向挡板 + 风扇垫片）：罩在顶板后左角的 40mm 排气风扇上。

运行：.venv/Scripts/python.exe cad/parts/exhaust_hood.py → cad/out/exhaust_hood/{body,lid,flap,pad}.stl
局部坐标：原点 = 罩子底面外框的前左角（落在顶板上面），x 往右、y 往后（顶板后沿）、z 往上。
- 顶板 → 垫片 2 厚 → 风扇（硬框 11、连橡胶垫 12，2026-12-23 人量）→ 罩子里的 45° 台阶压住风扇上沿（风扇不用螺丝）。
- 风扇线（扁平 4×1）：出线的那个角朝前右，线沿罩子内壁凹槽往下，从垫片缺口进 Ø35 孔。垫片翻面 / 转 90° 就能对上角的另一条边。
- 台阶下面是 45° 斜面（直立打印不用支撑），台阶上开 Ø35 出风口。
- 挡板铰在后边：两根销子落在侧壁的竖槽里，顶盖伸下来的两根小柱压住销子不让它跳出来。
  风扇转：风把挡板吹开，从前、左、右三面的百叶缝出去；风扇停：挡板靠自重落下盖住出风口，箱子密封。
- 固定：前、右两片翼板（朝顶板里面）各 1 颗 ST3.5×12 木螺丝，穿 4 进 8，不穿透 12mm 顶板。
  后、左两边离顶板边只有 3.5mm，放不下翼板。
- 顶上看不到线；垫片缺口用密封胶泥堵上。
打印：主体正放；顶盖倒放（顶面贴床）；挡板、垫片平放。
"""
from __future__ import annotations

import cadquery as cq

from print_common import P, blk, cyl_z, export

E = P["prints"]["exhaust_hood"]
O, WL = E["out"], E["wall"]
I0, I1 = WL, O - WL                       # 里面
C = O / 2
PAD = E["pad_t"]
RUB = (E["fan_rubber_h"] - E["fan_h"]) / 2   # 橡胶垫每面凸出多少（按两面一样算）
FAN_Z0, FAN_Z1 = PAD + RUB, PAD + RUB + E["fan_h"]   # 硬框
LZ0 = E["ledge_z"]                        # 台阶底（0.2 的整数倍）
LZ1 = LZ0 + 4                             # 台阶顶（挡板坐在这里）
BH, LT = E["body_h"], E["lid_t"]
FL = 37.0                                 # 挡板边长（盖住 Ø35，搭在台阶上 1mm）
F0, F1 = C - FL / 2, C + FL / 2
PIN_Y = F1                                # 轴在挡板后沿正上方：掀开时后沿不会往下顶台阶
PIN_Z = LZ1 + E["pin_d"] / 2 - 0.3        # 轴底削平 0.3，平放打印粘得住床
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
    # 走线凹槽：前右角两面内壁（顶上 45° 收口，直立打印不用支撑）
    d, wl = E["wire_pocket"], E["wire_pocket_l"]
    b = b.cut(blk(I1 - wl, I1 + d, I0 - d, I0 + 0.1, -1, LZ0)).cut(blk(I1 - 0.1, I1 + d, I0 - d, I0 + wl, -1, LZ0))
    b = b.cut(cq.Workplane("YZ").polyline([(I0 + 0.01, LZ0 - 0.01), (I0 - d, LZ0 - 0.01), (I0 + 0.01, LZ0 + d)]).close().extrude(wl).translate((I1 - wl, 0, 0)))
    b = b.cut(cq.Workplane("XZ").polyline([(I1 - 0.01, LZ0 - 0.01), (I1 + d, LZ0 - 0.01), (I1 - 0.01, LZ0 + d)]).close().extrude(-wl).translate((0, I0, 0)))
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
        l = l.union(blk(x0, x1, POCK[0] + 0.3, POCK[1] - 0.3, PIN_Z + E["pin_d"] / 2 + 0.8, BH + 0.5))
    return l


def flap() -> cq.Workplane:
    f = blk(F0, F1, F0, F1, LZ1, LZ1 + E["flap_t"])
    def pin(x0, x1):
        return cq.Workplane("YZ").center(PIN_Y, PIN_Z).circle(E["pin_d"] / 2).extrude(x1 - x0).translate((x0, 0, 0))
    f = f.union(pin(I0 - 1.8, I1 + 1.8))                                   # 一整根轴（原来两小截只连着 0.2，一碰就断）
    return f.cut(blk(-5, O + 5, -5, O + 5, LZ1 - 5, LZ1))


def pad() -> cq.Workplane:
    """风扇垫片：40×40×2，中间 Ø35，前边靠右一个走线缺口。"""
    w = E["wire_slot_w"]
    return blk(C - 20, C + 20, C - 20, C + 20, 0, PAD).cut(cyl_z(C, C, -1, 35, PAD + 2)).cut(blk(C + 8, C + 8 + w, C - 21, C - 8, -1, PAD + 1))


def vol(a: cq.Workplane, b: cq.Workplane) -> float:
    return sum(abs(s.Volume()) for s in a.intersect(b).vals())


def main() -> None:
    b, l, f, p = body(), lid(), flap(), pad()
    fan = blk(C - 20, C + 20, C - 20, C + 20, FAN_Z0, FAN_Z1)
    wire = blk(C + 9, C + 13, C - 21.2, C - 20.2, 0.5, FAN_Z1).union(blk(C + 9, C + 13, C - 21.2, C - 10, 0.5, 1.5))   # 线 4×1
    info = export("exhaust_hood", {"body": b, "lid": l, "flap": f, "pad": p},
                  {"风扇硬框 40×40×11": fan, "风扇线 4×1": wire},
                  {"装法": "垫片放顶板上对准 Ø35 孔 → 插头和线穿下去 → 风扇放垫片上，出线角朝前右、往上吹 → 罩主体套上、2 颗 ST3.5×12 → 挡板销子落进侧壁竖槽 → 压上顶盖"})
    for n1, a, n2, c in (("body", b, "flap", f), ("body", b, "lid", l), ("lid", l, "flap", f)):
        if a.intersect(c).vals() and abs(a.intersect(c).val().Volume()) > 0.5:
            print(f"❌ {n1} 和 {n2} 重叠")
    # 压紧：风扇从坐实的位置往上抬多少会碰到台阶；连橡胶垫时被压多少
    play = next(i / 20 for i in range(41) if vol(b, fan.translate((0, 0, i / 20))) > 0.01)
    squash = PAD + E["fan_rubber_h"] - (LZ0 + 0.3 + (I1 - I0 - 40) / 2 - 0.2)
    print(("✅" if play <= 0.3 else "❌") + f" 硬框往上最多晃 {play:.2f} mm；橡胶垫（在框边上时）压缩约 {squash:.1f} mm")
    # 挡板：允许销子在槽里抬 0.6，从 0 转到碰顶盖
    top, bad = 0, []
    for a in range(0, 61, 5):
        r = f.rotate((0, PIN_Y, PIN_Z), (1, PIN_Y, PIN_Z), -a)
        if min(vol(r.translate((0, 0, u)), b) for u in (0, 0.2, 0.4, 0.6)) > 0.05:
            bad.append(a)
        elif vol(r, l) < 0.05 and not bad:
            top = a
    c = f.val().Center()
    m = f.val().Volume() / 1e9 * 1270
    pa = m * 9.81 * (PIN_Y - c.y) / (3.14159 * 0.0175 ** 2 * (PIN_Y - C))
    print(("✅" if top >= 30 and not [x for x in bad if x <= top] else "❌") + f" 挡板能转到 {top}°（到顶盖停）；重 {m * 1000:.1f} g，掀开约需 {pa:.0f} Pa（PETG 1270 kg/m³ 估算；风扇静压没有资料，要实测）")


if __name__ == "__main__":
    main()
