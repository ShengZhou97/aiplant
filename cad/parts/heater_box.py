"""风扇 + PTC 支架（暖风盒，3D 打印 ASA / PC，打 1 个）：贴在展示盒后左角，循环风扇 → 过渡风道 → PTC，暖风朝前门吹。

运行：.venv/Scripts/python.exe cad/parts/heater_box.py
输出：cad/out/heater_box/heater_box.stl、.step、info.json

尺寸来源：cad/params.json 的 heaters.ptc（PTC 人实测 93×31×25，photo/PTC.jpg）和 heaters.heater_box。
局部坐标（和 cad/layout.py 同方向，只是原点不同）：
  x 0 = 贴左侧板的面，往右为正
  y 0 = 贴后板的面，往前为负（暖风往 -y 吹）
  z 0 = 支架最低点
从后往前：后板 | 15mm 进风空隙 | 风扇 40×40×10 | 风扇板 3 | 过渡风道 12（Ø38 圆 → 63×25 方，对准波纹片窗口）| 法兰板 3 | PTC 25
固定到箱子：左板（x=0 整面）+ 右后立板（y=0 那一窄条）贴黑色 3M VHB，粘在左侧板和后板内侧——不打孔。
风扇：4 颗 M3 自攻螺丝从后面穿过风扇角孔，拧进风扇板前面的 4 个凸台。
PTC：两个挂耳各 1 颗 M4×16 螺丝 + 螺母，穿法兰板前面的台（挂耳在 PTC 厚度中间，平挂耳离贴法兰那面 7.8、接线端那头 2 → 两个台一高一矮，人实测 2026-12-19）和长圆孔（人量的“离边 3.2 / 2.7mm”是孔边还是孔心待确认，长圆孔两种都装得上）。
打印：左板贴打印床（侧躺），风道不用支撑；ASA / PC，不用 PLA / PETG（贴着 PTC）。
"""
from __future__ import annotations

import json
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
P = json.loads((ROOT / "cad/params.json").read_text(encoding="utf-8"))
PT, HB = P["heaters"]["ptc"], P["heaters"]["heater_box"]
OUT = ROOT / "cad/out/heater_box"

T = HB["t"]
ZC = HB["zc"]                                    # 风扇和 PTC 的中心高度
FAN, FAN_T = 40.0, 10.0
FAN_CX = T + PT["fin_center_from_tab_end"]       # PTC 挂耳那端贴左板
Y_FAN_BACK = -HB["back_gap"]
Y_FAN_FRONT = Y_FAN_BACK - FAN_T
Y_PLATE = Y_FAN_FRONT - T                        # 风扇板前面
Y_DUCT = Y_PLATE - HB["duct"]                    # 风道出口 = 法兰板后面
Y_FLANGE = Y_DUCT - T                            # 法兰板前面 = PTC 后面
Y_PTC = Y_FLANGE - PT["t"]                       # PTC 前面（暖风出口）
X_PTC0, X_PTC1 = T, T + PT["l"]
Z_PTC0 = ZC - PT["w"] / 2
WIN_W, WIN_H = 63.0, 25.0                        # 波纹片窗口（照片估：63 长、两排共约 25 高）
X_RIGHT = FAN_CX + FAN / 2 + 3                   # 右后立板左边
H = ZC + FAN / 2 + 3                             # 总高


def blk(x0, x1, y0, y1, z0, z1):
    return cq.Workplane().box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl_y(x, z, y0, dia, length):
    """沿 -y 方向的圆柱，从 y0 往前长 length。"""
    return cq.Workplane("XZ").center(x, z).circle(dia / 2).extrude(length).translate((0, y0, 0))


def slot_y(xa, xb, z, y0, w, length):
    """沿 y 的长圆孔：孔心从 xa 到 xb。"""
    return cq.Workplane("XZ").center((xa + xb) / 2, z).slot2D(xb - xa + w, w).extrude(length).translate((0, y0, 0))


def body() -> cq.Workplane:
    left = blk(0, T, Y_PTC - 3, 0, 0, H)                                         # 左板：整面贴 VHB
    plate = blk(T, X_RIGHT + 8, Y_PLATE, Y_FAN_FRONT, 0, H)                  # 风扇板
    right = blk(X_RIGHT, X_RIGHT + 8, Y_FAN_FRONT, 0, 0, H)                  # 右后立板：背面贴 VHB
    tray = blk(T, X_PTC1, Y_PTC - 3, Y_PLATE, Z_PTC0 - T, Z_PTC0)                # PTC 底托
    flange = blk(T, X_PTC1, Y_FLANGE, Y_DUCT, Z_PTC0 - T, Z_PTC0 + PT["w"])  # 法兰板
    lip = blk(T, X_PTC1, Y_PTC - 3, Y_PTC, Z_PTC0 - T, Z_PTC0 + 3)           # 底托前沿挡边（PTC 前面）：PTC 不会往前滑
    # 过渡风道：Ø38 圆 → 63×25 方（外壁 2mm）。先并上实心的外形，最后整体挖掉里面的通道
    # （通道两头各多伸 1mm 进风扇板 / 法兰板：端面和板面重合时布尔运算会坏，2026-12-17 踩过）
    def loft(d, w, h, y0, length):
        return (cq.Workplane("XZ", origin=(0, y0, 0)).center(FAN_CX, ZC).circle(d / 2)
                .workplane(offset=length).rect(w, h).loft(ruled=True))
    b = left.union(plate).union(right).union(tray).union(flange).union(lip)
    b = b.union(loft(38 + 4, WIN_W + 4, WIN_H + 4, Y_PLATE + 0.5, HB["duct"] + 1))
    # 风扇 4 个凸台（在风道外面）
    k = HB["fan_hole_pitch"] / 2
    for sx in (-1, 1):
        for sz in (-1, 1):
            b = b.union(cyl_y(FAN_CX + sx * k, ZC + sz * k, Y_PLATE + 0.5, 6.5, 4.5))
    # 孔：风扇进风孔、风道通道、出口窗口、风扇自攻孔
    b = b.cut(cyl_y(FAN_CX, ZC, Y_FAN_FRONT + 1, 38, T + 1.5))
    b = b.cut(loft(38, WIN_W, WIN_H, Y_PLATE + 0.5, HB["duct"] + 1))
    b = b.cut(blk(FAN_CX - WIN_W / 2, FAN_CX + WIN_W / 2, Y_FLANGE - 1, Y_DUCT + 0.6, ZC - WIN_H / 2, ZC + WIN_H / 2))
    for sx in (-1, 1):
        for sz in (-1, 1):
            b = b.cut(cyl_y(FAN_CX + sx * k, ZC + sz * k, Y_FAN_FRONT + 1, 2.6, T + 6))
    # PTC 挂耳 M4 长圆孔：孔心离端头 3.2–5.35（左）/ 2.7–4.85（右）
    # 2026-12-19 加：挂耳在 PTC 厚度中间（离贴法兰的那面 ear_gap），法兰板前面做两个台垫住挂耳，不然螺丝一拧会把挂耳拉弯
    r = PT["hole_d"] / 2
    for (xa, xb), g in zip(((X_PTC0 + PT["hole_edge"][0], X_PTC0 + PT["hole_edge"][0] + r),
                            (X_PTC1 - PT["hole_edge"][1] - r, X_PTC1 - PT["hole_edge"][1])), PT["ear_gap"]):
        sx0, sx1 = max(X_PTC0, xa - 4.0), min(X_PTC1, xb + 4.0)
        b = b.union(blk(sx0, sx1, Y_FLANGE - g, Y_FLANGE + 0.5, ZC - 6, ZC + 6))
        # 2026-12-19 修：slot_y 是从 y0 往 -y（往前）挖的，原来 y0 = 法兰板前面 -1，整段挖在空气里、孔根本没穿（人发现）。
        # 改成从法兰板后面（Y_DUCT）+1 开始往前挖，穿过法兰板和台
        b = b.cut(slot_y(xa, xb, ZC, Y_DUCT + 1, 4.5, T + g + 2))
        if xb + 2.25 > X_PTC1 - 1.5:                                       # 孔外边离末端不到 1.5（接线端那头只剩 0.45 的薄条，打不出来）→ 开口成 U 形槽
            b = b.cut(blk(xa, X_PTC1 + 1, Y_FLANGE - g - 1, Y_DUCT + 1, ZC - 2.25, ZC + 2.25))
    assert b.val().Volume() > 10000, "支架体积不对（布尔运算坏了）"
    return b


EAR_L = 11.0   # 挂耳从端头往里伸多长（照片估约 11，台只占端头到孔外 4mm，不碰外框）


def dummies() -> dict:
    """PTC 分成三块：中间的外框（满厚 25）+ 两头的挂耳（2 厚，离贴法兰那面 ear_gap）。台要正好顶到挂耳，不能顶到外框。"""
    d = {"风扇 40×40×10": blk(FAN_CX - FAN / 2, FAN_CX + FAN / 2, Y_FAN_FRONT, Y_FAN_BACK, ZC - FAN / 2, ZC + FAN / 2),
         "PTC 外框": blk(X_PTC0 + EAR_L + 0.5, X_PTC1 - EAR_L - 0.5, Y_PTC, Y_FLANGE, Z_PTC0, Z_PTC0 + PT["w"])}
    for n, (x0, x1), g in (("平挂耳", (X_PTC0, X_PTC0 + EAR_L), PT["ear_gap"][0]), ("接线端挂耳", (X_PTC1 - EAR_L, X_PTC1), PT["ear_gap"][1])):
        d[f"PTC {n}"] = blk(x0, x1, Y_FLANGE - g - PT["ear_t"], Y_FLANGE - g, ZC - 9, ZC + 9)
    return d


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    b = body()
    problems = []
    # 2026-12-19 加：每个孔都要真的打穿——沿孔的轴线放一根细棒，和支架重叠就说明孔没穿
    r = PT["hole_d"] / 2
    holes = {"PTC 平挂耳 M4 孔": (X_PTC0 + PT["hole_edge"][0] + r / 2, PT["ear_gap"][0]),
             "PTC 接线端 M4 孔": (X_PTC1 - PT["hole_edge"][1] - r / 2, PT["ear_gap"][1])}
    for n, (x, g) in holes.items():
        v = b.intersect(cyl_y(x, ZC, Y_DUCT + 0.5, 2.0, T + g + 1)).val().Volume()
        if v > 0.1:
            problems.append(f"{n} 没打穿（棒子和支架重叠 {v:.1f} mm³）")
    k = HB["fan_hole_pitch"] / 2
    for sx in (-1, 1):
        for sz in (-1, 1):
            v = b.intersect(cyl_y(FAN_CX + sx * k, ZC + sz * k, Y_FAN_FRONT, 1.5, T + 4)).val().Volume()
            if v > 0.1:
                problems.append(f"风扇孔 ({sx:+d},{sz:+d}) 没打穿（重叠 {v:.1f} mm³）")
    for n, d in dummies().items():
        v = b.intersect(d).val().Volume()
        if abs(v) > 1.0:
            problems.append(f"{n} 和支架重叠 {v:.0f} mm³")
    cq.exporters.export(b, str(OUT / "heater_box.stl"))
    cq.exporters.export(b, str(OUT / "heater_box.step"))
    bb = b.val().BoundingBox()
    info = {"外形 mm": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)],
            "包围盒（局部 xmin,ymin,zmin,xmax,ymax,zmax）": [round(v, 2) for v in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)],
            "风扇（局部）": [FAN_CX - FAN / 2, Y_FAN_FRONT, ZC - FAN / 2, FAN, FAN_T, FAN],
            "PTC（局部）": [X_PTC0, Y_PTC, Z_PTC0, PT["l"], PT["t"], PT["w"]],
            "VHB 贴合面": {"左侧板": f"{3 - Y_PTC:.0f}×{H:.0f} mm", "后板": f"8×{H:.0f} mm"},
            "体积 cm3": round(b.val().Volume() / 1000, 1), "问题": problems}
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    print(("✅" if not problems else "❌") + f" 暖风盒支架 {info['外形 mm']} mm，{info['体积 cm3']} cm³，问题 {problems or '0 个'} → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
