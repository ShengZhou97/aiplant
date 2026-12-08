"""参数化布局：现成有机玻璃展示盒（内径 25×25×60cm，前开门，上下密度板）+ 底座。

只用 Python 标准库。运行：
    python cad/layout.py

输出：
    cad/out/layout.json   零件清单（位置、尺寸、分组、设计理由、开孔位置）
    cad/out/layout.html   3D 预览（用本地网页服务打开，可旋转、悬停看理由）

设计原则：
- 展示盒买来不切割；**所有开孔都开在上下密度板或水箱盖上，亚克力一个孔都不打**（2.5mm 亚克力钻孔容易裂）
- 水箱盖就是隔板：水箱连盖子、连植物是一个整体，开前门就能端出来
- 碰到营养液的材料一律食品级（见 docs/step3-design.md）
- 尺寸为设计值；第 4 步确定真实模块后用模块库数据替换
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
P = json.loads((HERE / "params.json").read_text(encoding="utf-8"))

TA, TW = P["acrylic_t"], P["wood_t"]
# 商家给的是内径；外形 = 内径 + 板厚
W = P["box"]["inner_w"] + 2 * TA
D = P["box"]["inner_d"] + 2 * TA
H = P["box"]["inner_h"] + 2 * TW
XPS = P["ext_insulation"]["xps_t"]
BASE_H = P["base"]["h"]
R = P["reservoir"]
HS = P["heat_stack"]
L = P["lamp"]
CX, CY = W / 2, D / 2

Z_IN_BOTTOM = TW            # 箱内底面（底板上表面）
Z_IN_TOP = H - TW           # 箱内顶面（顶板下表面）
Z_RES = Z_IN_BOTTOM + HS["xps_under"] + HS["pad"]   # 水箱底
Z_LID_TOP = Z_RES + R["h"] + R["lid_t"]             # 水箱盖上表面 = 植物“地面”
Z_LAMP_BOTTOM = Z_IN_TOP - L["gap_below_top"] - L["t"]

parts: list[dict] = []


def box(name, group, x, y, z, w, d, h, color, why, opacity=1.0, hole_in=None):
    parts.append(dict(name=name, group=group, shape="box", x=x, y=y, z=z, w=w, d=d, h=h,
                      color=color, opacity=opacity, why=why, hole_in=hole_in))


def cyl(name, group, cx, cy, z, dia, h, color, why, opacity=1.0, axis="z", hole_in=None):
    parts.append(dict(name=name, group=group, shape="cyl", cx=cx, cy=cy, z=z, dia=dia, h=h,
                      axis=axis, color=color, opacity=opacity, why=why, hole_in=hole_in))


# ================= 底座（展示盒下方） =================
box("底座（木或 3D 打印，带散热孔）", "底座", 0, 0, -BASE_H, W, D, BASE_H, "#8a6f4d",
    "放控制板、气泵、屏幕和箱外传感器。电子器件和 220V 适配器的低压输出都在箱外、远离水；线和管从展示盒底板穿上去。",
    opacity=0.35)
SCR_W, SCR_H = 72, 52   # 2.4 寸屏模块外形，第 4 步按真实模块更新
box("2.4 寸彩屏（底座正面）", "互动", CX - SCR_W / 2 - 20, -4, -BASE_H + 9, SCR_W, 4, SCR_H, "#3355ff",
    "时间、日程、表情、你和植物的温湿度。装在固定不动的底座上，不随前门开合。")
box("箱外温湿度传感器（底座正面右侧）", "传感器", CX + SCR_W / 2 - 5, -8, -BASE_H + 40, 20, 8, 15, "#ffd24d",
    "测你所在环境：提醒你加衣、喝水；控制系统用它判断换气能不能除湿、估算前门内壁温度。远离顶部灯散热片。")
box("TVOC 传感器（底座正面右侧，仅供参考）", "传感器", CX + SCR_W / 2 - 5, -8, -BASE_H + 12, 20, 8, 12, "#ffd24d",
    "反映空气变差的趋势（香水、清洁剂、做饭）。读数不精确，显示时标注“仅供参考”。")
cyl("吹气口（底座正面左侧）", "互动", 25, -10, -BASE_H + 35, 14, 14, "#ff9f43",
    "对着这里轻轻吹半口气。管路：吹口 → 单向阀 → 冷凝瓶 → 过滤棉 → 穿过底板 → 箱内循环风扇进风口旁。", axis="y")
box("控制盒 ESP32 + MOS 驱动（底座内）", "电子", 120, 120, -BASE_H + 10, 110, 90, 30, "#6c757d",
    "ESP32-S3 开发板 + 驱动板。在箱外，远离水和高湿。")
box("气泵（底座内，垫减震泡棉）", "根区", 20, 150, -BASE_H + 10, 60, 40, 40, "#6c757d",
    "噪音和发热留在箱外；减震泡棉防止振动传到桌面。气管穿过底板接到水箱盖。")

# ================= 展示盒 =================
box("密度板底板 12mm（展示盒自带）", "箱体", 0, 0, 0, W, D, TW, "#c8a273",
    "可以钻孔：气管、线缆、吹气管、排水管、进气口都从这里穿，亚克力不打孔。密度板（MDF）遇水会膨胀变形：内侧和所有孔壁刷防水漆，再铺一层 PP 薄板或防水垫，水箱漏水时先接住。",
    hole_in="wood_bottom")
box("密度板顶板 12mm（展示盒自带）", "箱体", 0, 0, H - TW, W, D, TW, "#c8a273",
    "开灯板散热孔（散热片露在箱外）、排气风扇孔、传感器线孔。原装饰灯拆掉或留作夜灯。",
    hole_in="wood_top")
box("前门（单层亚克力 2.5mm，合页单开门）", "箱体", 0, -TA, Z_IN_BOTTOM, W, TA, Z_IN_TOP - Z_IN_BOTTOM, "#9fd3ff",
    "唯一透明的一面：看植物、摄像头拍照都透过它。循环风扇对着它吹，湿度 ≤70% 时冬天不起雾（sim/out/thermal_report.md）。"
    "摸植物、授粉、换水都开这扇门。下部外侧贴黑膜挡住水箱。", opacity=0.15)
box("前门下部黑膜", "箱体", 0, -TA - 0.5, Z_IN_BOTTOM, W, 0.5, Z_LID_TOP - Z_IN_BOTTOM, "#222222",
    "挡住水箱和根部，外观整洁。", opacity=0.8)
for name, x, y, w, d in [("左侧板", 0, 0, TA, D), ("右侧板", W - TA, 0, TA, D), ("后板", 0, D - TA, W, TA)]:
    box(f"{name}（亚克力 2.5mm）", "箱体", x, y, Z_IN_BOTTOM, w, d, Z_IN_TOP - Z_IN_BOTTOM, "#9fd3ff",
        "展示盒自带。外面贴可拆保温板后，这一面不再起雾。", opacity=0.12)
box("左侧外贴保温板（XPS 20mm，可拆）", "保温", -XPS, 0, Z_IN_BOTTOM, XPS, D, Z_IN_TOP - Z_IN_BOTTOM, "#e9e4d4",
    "三面外贴保温，散热从约 44W 降到约 23W（寒冷夜间），这三面也不再起雾。想看侧面时拆下。内侧可贴反光膜。", opacity=0.55)
box("右侧外贴保温板（XPS 20mm，可拆）", "保温", W, 0, Z_IN_BOTTOM, XPS, D, Z_IN_TOP - Z_IN_BOTTOM, "#e9e4d4",
    "同左侧。", opacity=0.55)
box("后侧外贴保温板（XPS 20mm，可拆）+ 内侧刻度网格", "保温", 0, D, Z_IN_BOTTOM, W, XPS, Z_IN_TOP - Z_IN_BOTTOM, "#f4f4f4",
    "后板亚克力内侧贴白色 1cm 网格纸：反光补光，也是摄像头测株高的标尺。", opacity=0.6)

# ================= 根区 =================
box("XPS 隔热垫 10mm", "根区", CX - R["w"] / 2, CY - R["d"] / 2, Z_IN_BOTTOM, R["w"], R["d"], HS["xps_under"], "#e9e4d4",
    "让加热垫的热量往上走，不烤底板。")
box("12V 加热垫（约 30W）", "根区", CX - 75, CY - 75, Z_IN_BOTTOM + HS["xps_under"], 150, 150, HS["pad"], "#e0603a",
    "从底部加热营养液，根温最重要；热量再向上温暖整个箱子。只用 12V。电线从底板穿到底座。")
for i, (bx, by) in enumerate([(CX - R["w"] / 2 - 12, CY), (CX + R["w"] / 2 + 2, CY), (CX, CY + R["d"] / 2 + 2)]):
    box(f"水箱定位块 {i + 1}（拧在底板上）", "根区", bx - (0 if i < 2 else 15), by - 15 if i < 2 else by, Z_IN_BOTTOM,
        10 if i < 2 else 30, 30 if i < 2 else 10, 20, "#a0815c",
        "水箱从前门推进去就到位，不会晃。密度板能直接拧螺丝（用自攻螺丝，别太靠边）。")
box("水箱（食品级 PP，不透光）", "根区", CX - R["w"] / 2, CY - R["d"] / 2, Z_RES, R["w"], R["d"], R["h"], "#3a3a3a",
    "食品级 PP（底部标 5），黑色或深色防藻。和盖子、植物一起是一个整体：开前门整个端出来换水、清洗。", opacity=0.55)
box("营养液", "根区", CX - R["w"] / 2 + 3, CY - R["d"] / 2 + 3, Z_RES + 3, R["w"] - 6, R["d"] - 6, R["fill_h"], "#4f9bd9",
    "液面距定植杯底留空气层；幼苗期液面高、成株期液面低（根上部吸氧）。", opacity=0.45)
box("水箱盖 = 隔板（开定植孔、育苗孔、小孔）", "根区", CX - R["w"] / 2, CY - R["d"] / 2, Z_RES + R["h"], R["w"], R["d"], R["lid_t"],
    "#1a1a1a", "盖严：挡光防藻，也挡住营养液表面的蒸发（湿度来源之一）。PP 盖用开孔器或烙铁开孔，不会裂。",
    hole_in="lid")
cyl("气石", "根区", CX + 60, CY + 60, Z_RES + 5, 25, 15, "#cccccc",
    "气泡给根供氧，同时带动水循环，水温、养分均匀。")
cyl("水温探头（不锈钢防水 DS18B20）", "根区", CX - 70, CY + 60, Z_RES + 20, 6, R["h"], "#ffd24d",
    "测根区水温，加热垫闭环控制。不锈钢外壳，食品安全。")
box("浮球水位开关（PP 浮球）", "根区", CX - 85, CY - 85, Z_RES + 60, 20, 20, 30, "#ffd24d",
    "缺水报警，停止加热防干烧。选 PP 浮球，不选黄铜（可能含铅）。")
cyl("触摸电极（316 不锈钢丝）", "互动", CX + 20, CY - 20, Z_RES + 10, 3, R["fill_h"] + 30, "#c0c0c0",
    "营养液和植物都导电：摸植物时电容变化，ESP32 触摸引脚检测到。用 316 不锈钢，不用铜（铜离子对植物有毒）。")
cyl("加水口（水箱盖前方，带盖）", "根区", CX - 60, CY - 80, Z_RES + R["h"], 20, 12, "#88ccee",
    "开前门，从这里倒入营养液，不用拿出植物。")
cyl("虹吸排水管（食品级硅胶）→ 底座内阀门", "根区", CX + 85, CY - 85, -BASE_H + 20, 8, Z_RES + R["h"] + BASE_H - 20, "#88ccee",
    "从水箱底部经底板通到底座的阀门；底座比水箱低，打开阀门靠虹吸放掉旧营养液。拿出水箱前先拔开快插接头。",
    hole_in="wood_bottom")
box("漏水检测（底板上）", "安全", 20, 20, Z_IN_BOTTOM, 40, 20, 2, "#ff4d4d",
    "水箱漏水时报警并切断加热。")

# ================= 植物 =================
cyl("定植杯 2 寸（正中心）", "植物", CX, CY, Z_LID_TOP - P["net_cup"]["h"], P["net_cup"]["d"], P["net_cup"]["h"], "#555555",
    "正对灯板中心，光照最均匀。")
cyl("育苗孔（扦插 / 备用苗）", "植物", CX + 70, CY - 65, Z_LID_TOP - 30, P["nursery_hole"]["d"], 30, "#777777",
    "放小海绵块：剪下健康侧芽插进去，泡在同一箱营养液里一两周生根；平时放一棵备用苗。")
pmax = P["plant"]["max_height"]
cyl("Micro-Tom 成株包络（约 25cm 高）", "植物", CX, CY, Z_LID_TOP, P["plant"]["max_width"], pmax, "#5cb85c",
    "检查空间：最大高度、宽度不能碰到灯和侧壁。", opacity=0.25)
cyl("引导线（吊绳）", "植物", CX, CY, Z_LID_TOP, 2, Z_LAMP_BOTTOM - Z_LID_TOP, "#ffffff",
    "从灯板旁的挂钩垂到定植杯，主茎绕着往上长，挂果后不倒。")
box("振动马达（挂钩处）", "互动", CX - 8, CY + 105, Z_LAMP_BOTTOM - 12, 16, 16, 10, "#b36bff",
    "振动顺着吊绳传到整株：人不在时自动授粉。")

# ================= 光、气流、箱内传感器、摄像头 =================
box("LED 植物灯板（挂在顶板下，散热片穿出顶板）", "光", CX - L["w"] / 2, CY - L["d"] / 2, Z_LAMP_BOTTOM, L["w"], L["d"], L["t"],
    "#fff2a8", "固定高度，苗小时调暗。散热片从顶板开孔穿出，大部分热量留在箱外。", hole_in="wood_top")
box("循环风扇 40mm（后左低处，斜对前门吹）", "气流", 15, D - TA - 20, Z_LID_TOP + 30, 40, 15, 40, "#7fd1b9",
    "常开低速：吹前门内壁防雾（最关键）、温度均匀、轻摇植株让茎更壮；吹气口的 CO₂ 在它进风侧，马上混匀。"
    "用支架固定在底板上，不在亚克力上打孔。")
box("排气风扇 40mm（顶板后右）", "气流", W - 60, D - 60, H - TW, 40, 40, TW, "#7fd1b9",
    "湿度或 CO₂ 过高时运行。热湿空气往上走，从顶部排出最顺。", hole_in="wood_top")
box("进气口 + 过滤棉 + 挡板（底板前左）", "气流", 15, 15, 0, 30, 30, TW, "#7fd1b9",
    "排气时房间空气从底部进入（经底座的通风孔）。冬天冷空气含水少，进箱加热后就是干燥空气。平时挡板关闭保持密封。",
    hole_in="wood_bottom")
box("箱内温湿度 + CO₂ 传感器（吊在顶板下，冠层高度）", "传感器", W - 55, CY - 20, Z_LID_TOP + 200, 40, 40, 50, "#ffd24d",
    "用硬线从顶板吊下来，位于冠层高度、右前方；带孔遮光罩防灯直射；离吹气口和循环风扇最远，测到的是混合后的空气。",
    hole_in="wood_top")
CAM_Z = H + 5
box("摄像头（顶板前沿支架上，前门上方）", "传感器", CX - 20, -55, CAM_Z, 40, 40, 40, "#ffd24d",
    "支架固定在顶板上，不连前门：开门时门从下方转过，角度不变。向下约 35° 透过前门拍整株和后侧刻度网格；遮光罩防反光；在箱外，避开高湿。")


# ================= 检查 =================
def checks() -> list[tuple[str, bool, str]]:
    res = []
    plant_top = Z_LID_TOP + pmax
    gap = Z_LAMP_BOTTOM - plant_top
    res.append(("植株顶到灯的距离", gap >= L["min_clearance"], f"{gap:.0f} mm（要求 ≥ {L['min_clearance']} mm）"))
    inner_w = W - 2 * TA
    side = (inner_w - R["w"]) / 2
    res.append(("水箱放得进展示盒、能从前门拿出", side >= 12, f"水箱两侧各留 {side:.1f} mm（定位块 10mm）"))
    pside = (inner_w - P["plant"]["max_width"]) / 2
    res.append(("植株不碰侧壁", pside >= 10, f"单侧余量 {pside:.0f} mm"))
    liquid_top = Z_RES + 3 + R["fill_h"]
    cup_bottom = Z_LID_TOP - P["net_cup"]["h"]
    res.append(("液面位置合适（杯底最多浸入 20mm）", liquid_top <= cup_bottom + 20,
                f"液面 {liquid_top:.0f} mm，杯底 {cup_bottom:.0f} mm"))
    vol = (R["w"] - 6) * (R["d"] - 6) * R["fill_h"] / 1e6
    res.append(("营养液 4–5 L", 4.0 <= vol <= 5.5, f"{vol:.1f} L"))
    res.append(("摄像头在前门之上（开门不碰）", CAM_Z >= H, f"摄像头底 {CAM_Z} mm ≥ 箱顶 {H} mm"))
    acrylic_holes = [p["name"] for p in parts if p.get("hole_in") == "acrylic"]
    res.append(("亚克力不打孔", not acrylic_holes, "所有开孔在上下密度板或水箱盖上" if not acrylic_holes else "、".join(acrylic_holes)))
    total_h = BASE_H + H + 45
    res.append(("整机外形（含底座、摄像头、保温板）", True, f"约 {W + 2 * XPS:.0f} × {D + XPS + 60:.0f} × {total_h:.0f} mm"))
    return res


def main() -> int:
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    results = checks()
    data = {"params": P, "parts": parts, "checks": [dict(name=n, ok=o, detail=d) for n, o, d in results]}
    (out / "layout.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    template = (HERE / "viewer_template.html").read_text(encoding="utf-8")
    (out / "layout.html").write_text(template.replace("/*__LAYOUT__*/null", json.dumps(data, ensure_ascii=False)),
                                     encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"零件 {len(parts)} 个")
    for n, o, d in results:
        print(f"  {'✅' if o else '❌'} {n}: {d}")
    print(f"已生成 {out / 'layout.html'}")
    return 0 if all(o for _, o, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
