"""参数化箱体布局：从 params.json 生成零件清单，检查干涉，导出 3D 预览网页。

只用 Python 标准库。运行：
    python cad/layout.py

输出：
    cad/out/layout.json   零件清单（位置、尺寸、分组、设计理由），后续装配动画和 BOM 核对会用到
    cad/out/layout.html   3D 预览（浏览器打开，可旋转、悬停看零件说明）

这是第 3 步的布局草图：零件用方块和圆柱表示，尺寸是设计值；
第 4 步确定真实模块后，用模块库里的实际尺寸替换（第 5 步）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
P = json.loads((HERE / "params.json").read_text(encoding="utf-8"))

B = P["box"]
WALL_A = P["wall"]["double_acrylic"]
WALL_X = P["wall"]["xps"]
Z_DECK = P["zones"]["root_top_z"]
DECK_T = P["zones"]["deck_thickness"]
Z_LAMP = P["zones"]["lamp_z"]
R = P["reservoir"]
CX, CY = B["w"] / 2, B["d"] / 2   # 箱体中心

parts: list[dict] = []


def box(name, group, x, y, z, w, d, h, color, why, opacity=1.0):
    """x,y,z 为最小角坐标。"""
    parts.append(dict(name=name, group=group, shape="box", x=x, y=y, z=z, w=w, d=d, h=h,
                      color=color, opacity=opacity, why=why))


def cyl(name, group, cx, cy, z, dia, h, color, why, opacity=1.0, axis="z"):
    parts.append(dict(name=name, group=group, shape="cyl", cx=cx, cy=cy, z=z, dia=dia, h=h,
                      axis=axis, color=color, opacity=opacity, why=why))


# ---------------- 箱体 ----------------
W, D, H = B["w"], B["d"], B["h"]
box("底板（XPS 保温板 20mm）", "箱体", 0, 0, 0, W, D, WALL_X, "#d9d4c7",
    "底部不需要透明；XPS 保温好，减少向桌面散热。")
box("根区围板（黑色，不透光）", "箱体", 0, 0, WALL_X, W, D, Z_DECK - WALL_X, "#2b2b2b",
    "水箱所在的下层四周全部不透光，防止营养液长藻。前面一块用磁吸固定、可以拆下：清洗时把水箱从前面拉出来。", opacity=0.35)
box("定植板（黑色亚克力 5mm）", "箱体", 0, 0, Z_DECK, W, D, DECK_T, "#1a1a1a",
    "把根区和生长区隔开：挡住光线照到水面，也隔开水汽。中间开定植杯孔，边上开线缆和管路孔。")
grow_h = Z_LAMP - (Z_DECK + DECK_T)
box("前门（双层亚克力，可开）", "箱体", 0, -0.1, Z_DECK + DECK_T, W, WALL_A, grow_h, "#9fd3ff",
    "双层亚克力中间 10mm 空气层：计算表明配合箱内风扇、湿度 ≤80% 时不起雾（sim/out/thermal_report.md）。整块前门可打开，方便大操作。",
    opacity=0.18)
box("左侧板（双层亚克力）", "箱体", 0, 0, Z_DECK + DECK_T, WALL_A, D, grow_h, "#9fd3ff",
    "侧面透明便于观察；双层防雾。", opacity=0.18)
box("右侧板（双层亚克力）", "箱体", W - WALL_A, 0, Z_DECK + DECK_T, WALL_A, D, grow_h, "#9fd3ff",
    "同左侧板。", opacity=0.18)
box("后板（XPS + 白色刻度网格）", "箱体", 0, D - WALL_X, Z_DECK + DECK_T, W, WALL_X, grow_h, "#f4f4f4",
    "后面不需要透明，用保温板减少一半以上散热；内侧贴白色 1cm 网格纸：反光补光，同时作为摄像头测株高的标尺。")
box("灯舱 / 顶板（XPS）", "箱体", 0, 0, Z_LAMP, W, D, H - Z_LAMP, "#d9d4c7",
    "顶部保温。灯板固定在顶板下方，散热片穿出顶板到箱外，灯的热量大部分留在箱外。", opacity=0.6)

# ---------------- 根区：水 ----------------
box("水箱（不透光，约 4.8L）", "根区", CX - R["w"] / 2, CY - R["d"] / 2, R["z0"], R["w"], R["d"], R["h"], "#3a3a3a",
    "不透光防藻。单株 Micro-Tom 结果期用水量可控，4–5L 换一次水能用 1–2 周。", opacity=0.55)
box("营养液", "根区", CX - R["w"] / 2 + 3, CY - R["d"] / 2 + 3, R["z0"] + 3, R["w"] - 6, R["d"] - 6, R["fill_h"], "#4f9bd9",
    "液面距定植杯底留 1–2cm 空气层，幼苗期液面高、成株期液面低（根上部吸氧）。", opacity=0.45)
box("12V 加热垫（水箱下方）", "根区", CX - 75, CY - 75, R["z0"] - 2, 150, 150, 2, "#e0603a",
    "从底部加热营养液：根温最重要，水的热容大、温度稳；热量再向上加热整个箱子。只用 12V，箱内不走 220V。")
cyl("气石", "根区", CX + 60, CY + 60, R["z0"] + 5, 25, 15, "#cccccc",
    "气泡提供根部氧气，同时带动水循环（气升流），让水温、营养均匀。气泵放在箱外（噪音和热量都在外面）。")
cyl("水温探头 DS18B20", "根区", CX - 70, CY + 60, R["z0"] + 20, 6, 60, "#ffd24d",
    "测根区水温，用于加热垫闭环控制。远离加热垫中心，测到的是水的平均温度。")
box("浮球水位开关", "根区", CX - 80, CY - 80, R["z0"] + 60, 20, 20, 30, "#ffd24d",
    "低水位报警；水位过低时停止加热（防干烧）。")
cyl("加水管（通到箱外）", "根区", CX + 85, CY - 85, R["z0"] + 40, 8, Z_DECK - R["z0"] - 40 + DECK_T, "#88ccee",
    "从箱外加水，不用开门，箱内温湿度不受干扰。")
cyl("排水管 + 阀门（前下方，通到箱外）", "根区", CX - 60, -20, R["z0"] + 8, 8, CY - R["d"] / 2 + 20, "#88ccee",
    "换营养液：打开阀门把旧液放进水桶，再从加水管加新液，日常换水不用拆水箱、不用碰植物。", axis="y")
cyl("触摸电极（不锈钢丝）", "互动", CX + 20, CY - 20, R["z0"] + 10, 3, R["fill_h"] + 30, "#c0c0c0",
    "营养液和植物都导电：手摸植物时，电极对地电容变化，ESP32 的电容触摸引脚就能检测到。")
box("漏水检测（底板上）", "安全", 20, 20, WALL_X, 40, 20, 2, "#ff4d4d",
    "水箱漏水时报警并切断加热。")

# ---------------- 生长区 ----------------
deck_top = Z_DECK + DECK_T
cyl("定植杯 2 寸", "植物", CX, CY, deck_top - P["net_cup"]["h"], P["net_cup"]["d"], P["net_cup"]["h"], "#555555",
    "放在正中心，正对灯板中心，光照最均匀。定植板的孔比杯子大一圈（约 Ø80mm）：清洗水箱时，先把定植杯连根提起放进备用杯，再从前面拉出水箱。")
pmax = P["plant"]["max_height"]
cyl("Micro-Tom 成株包络（约 25cm 高）", "植物", CX, CY, deck_top, P["plant"]["max_width"], pmax, "#5cb85c",
    "用于检查空间：植株最大高度、宽度不能碰到灯和侧壁。", opacity=0.25)
cyl("引导线（吊绳）", "植物", CX, CY, deck_top, 2, Z_LAMP - deck_top, "#ffffff",
    "从灯舱底的挂钩垂到定植杯，主茎绕着向上长；挂果后不倒伏，也不遮挡摄像头。")
box("振动马达（挂钩处）", "互动", CX - 8, CY + 20, Z_LAMP - 12, 16, 16, 10, "#b36bff",
    "装在吊绳的挂钩上，振动顺着绳子传到整株：人不在时自动授粉。")
box("LED 灯板 + 散热片（散热片在箱外）", "光", CX - P["lamp"]["w"] / 2, CY - P["lamp"]["d"] / 2, Z_LAMP - P["lamp"]["t"],
    P["lamp"]["w"], P["lamp"]["d"], P["lamp"]["t"], "#fff2a8",
    "固定高度，不做升降：苗小时用 PWM 调暗而不是降低灯，结构简单、散热片可以留在箱外。")

# 传感器、风扇、吹气
box("温湿度 AHT20 + CO₂ 传感器（防辐射罩内）", "传感器", W - WALL_A - 45, CY - 20, deck_top + 150, 40, 40, 50, "#ffd24d",
    "装在右侧壁、冠层高度：测植物实际所处的空气。放在带孔的遮光罩里，避免灯直射导致读数偏高；离左侧吹气口最远，测到的是混合后的 CO₂。")
box("循环风扇 40mm（左侧壁）", "气流", WALL_A, CY - 20, deck_top + 40, 15, 40, 40, "#7fd1b9",
    "一直低速运转：吹拂壁面提高内表面温度（防雾的关键）、让温度均匀、轻微摇动植株使茎更壮。")
cyl("吹气口（单向阀 + 冷凝瓶 + 过滤棉）", "互动", 30, -40, deck_top + 30, 12, 60, "#ff9f43",
    "在左前方低处、循环风扇进风口旁：呼出的 CO₂ 立刻被风扇吹散混匀。单向阀防止箱内空气倒流到嘴边。", axis="y")
box("排气风扇 40mm（顶部后方）", "气流", W - 70, D - WALL_X - 45, Z_LAMP, 40, 40, 15, "#7fd1b9",
    "湿度或 CO₂ 过高时运行，把箱内空气排到外面。")
box("进气口 + 过滤棉（后板低处）", "气流", 40, D - WALL_X, deck_top + 20, 40, WALL_X, 30, "#7fd1b9",
    "排气时房间空气从低处进入：冷空气含水少，加热后就是干燥空气，这就是除湿原理。平时有挡板关闭，保持密封。")
cyl("手孔 Ø90（前门右下，带硅胶盖）", "互动", W - 70, -0.1, deck_top + 70, P["door"]["hand_port_d"], WALL_A, "#ff9f43",
    "不开整扇门就能伸手摸植物、授粉，箱内热量和湿气损失小。", opacity=0.6, axis="y")

# 箱外
CAM_Z = Z_LAMP + 8
box("摄像头（箱外，顶板支架上，前门上方）", "传感器", CX - 20, -55, CAM_Z, 40, 40, 40, "#ffd24d",
    "固定在顶板伸出的支架上，位于前门上沿之上：开门时门从摄像头下方转过，拍摄角度不变。"
    "放在箱外避开高湿；向下倾斜约 35°，透过前门上部拍整株和后板刻度网格；加遮光罩防反光。")
box("摄像头支架（固定在顶板）", "传感器", CX - 25, -60, Z_LAMP + 48, 50, 60, 4, "#999999",
    "支架只连接顶板，不连接前门。")
box("控制盒 ESP32 + MOS 驱动（箱外后方）", "电子", CX - 60, D + 5, 200, 120, 40, 90, "#6c757d",
    "电子器件全部在箱外：远离水和高湿，也方便维修。只有传感器和执行器的低压线穿过后板。")
SCR_W, SCR_H = 72, 52   # 2.4 寸屏模块外形，第 4 步按真实模块更新
box("2.4 寸彩屏（根区前挡板上）", "互动", CX - SCR_W / 2, -6, 45, SCR_W, 6, SCR_H, "#3355ff",
    "显示时间、日程、表情、你和植物的温湿度。放在根区前面：这里本来就不透光，在视线下方，不挡看植物。")
box("箱外温湿度传感器（屏幕右侧）", "传感器", CX + SCR_W / 2 + 15, -12, 60, 20, 12, 15, "#ffd24d",
    "测你所在环境的温湿度：屏幕上提醒你加衣、喝水；控制系统用它估算壁面温度防雾。"
    "放在前下方，远离顶部灯散热片、后方控制盒和电源，测到的才是你周围的空气。")
box("TVOC 传感器（屏幕右侧，仅供参考）", "传感器", CX + SCR_W / 2 + 15, -12, 85, 20, 12, 12, "#ffd24d",
    "反映空气“在变差”的相对趋势（香水、清洁剂、做饭等）。读数不精确，屏幕上明确标注“仅供参考”。")
box("气泵（箱外）", "根区", CX + 70, D + 5, 30, 60, 40, 40, "#6c757d",
    "噪音和发热都留在箱外，软管穿过后板接气石。")


# ---------------- 检查 ----------------
def checks() -> list[tuple[str, bool, str]]:
    res = []
    plant_top = deck_top + pmax
    gap = (Z_LAMP - P["lamp"]["t"]) - plant_top
    res.append(("植株顶到灯的距离", gap >= P["lamp"]["min_clearance"],
                f"{gap:.0f} mm（要求 ≥ {P['lamp']['min_clearance']} mm）"))
    res.append(("水箱放得进根区", R["z0"] + R["h"] <= Z_DECK and R["w"] <= W - 2 * WALL_X,
                f"水箱顶 {R['z0'] + R['h']} mm ≤ 定植板 {Z_DECK} mm"))
    side_gap = (W - 2 * WALL_A - P["plant"]["max_width"]) / 2
    res.append(("植株不碰侧壁", side_gap >= 10, f"单侧余量 {side_gap:.0f} mm"))
    res.append(("液面低于定植杯底", R["z0"] + R["fill_h"] <= deck_top - P["net_cup"]["h"] + 20,
                f"液面 {R['z0'] + R['fill_h']} mm，杯底 {deck_top - P['net_cup']['h']} mm（允许浸入 20mm）"))
    vol_l = (R["w"] - 6) * (R["d"] - 6) * R["fill_h"] / 1e6
    res.append(("营养液体积 4–5 L", 4.0 <= vol_l <= 5.5, f"{vol_l:.1f} L"))
    res.append(("摄像头在前门上沿之上（开门不碰）", CAM_Z >= Z_LAMP,
                f"摄像头底 {CAM_Z} mm ≥ 门上沿 {Z_LAMP} mm"))
    res.append(("屏幕在根区范围内", 45 + SCR_H <= Z_DECK, f"屏幕顶 {45 + SCR_H} mm ≤ 定植板 {Z_DECK} mm"))
    grow_vol = (W - 2 * WALL_A) * (D - WALL_A - WALL_X) * grow_h / 1e6
    res.append(("生长区空气体积（供热计算核对）", True, f"约 {grow_vol:.0f} L"))
    return res


def main() -> int:
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    results = checks()
    (out / "layout.json").write_text(json.dumps({"params": P, "parts": parts,
                                                 "checks": [dict(name=n, ok=o, detail=d) for n, o, d in results]},
                                                ensure_ascii=False, indent=1), encoding="utf-8")
    template = (HERE / "viewer_template.html").read_text(encoding="utf-8")
    html = template.replace("/*__LAYOUT__*/null", json.dumps({"params": P, "parts": parts,
                                                             "checks": [dict(name=n, ok=o, detail=d) for n, o, d in results]},
                                                            ensure_ascii=False))
    (out / "layout.html").write_text(html, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"零件 {len(parts)} 个")
    for n, o, d in results:
        print(f"  {'✅' if o else '❌'} {n}: {d}")
    print(f"已生成 {out / 'layout.html'}")
    return 0 if all(o for _, o, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
