"""参数化布局：现成有机玻璃展示盒（内径 25×25×60cm，前开门，上下密度板）+ 贴在右侧的窄高控制盒（一体）。

只用 Python 标准库（装配动画数据需要 pyyaml，没有就跳过）。运行：
    python cad/layout.py

输出：
    cad/out/layout.json   零件清单（位置、尺寸、分组、设计理由、开孔位置）
    cad/out/layout.html   3D 预览（用本地网页服务打开，可旋转、悬停看理由）

设计原则（v0.4）：
- 展示盒买来不切割，**不额外加板子**（不贴保温板、不做底座、不铺托板）
- **亚克力不打孔，底板也不打孔**：所有开孔集中在顶板上（2.5mm 亚克力钻孔容易裂；底板不打孔，漏水时不会顺着孔泡坏密度板）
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
R = P["reservoir"]
L = P["lamp"]
CB = P["control_box"]
HT = P["heaters"]
CX, CY = W / 2, D / 2

Z_IN_BOTTOM = TW            # 箱内底面（底板上表面）
Z_IN_TOP = H - TW           # 箱内顶面（顶板下表面）
Z_RES = Z_IN_BOTTOM + P["heat_stack"]["pad"]        # 水箱底（直接压在加热垫上）
Z_LID_TOP = Z_RES + R["h"] + R["lid_t"]             # 水箱盖上表面 = 植物“地面”
Z_LAMP_BOTTOM = Z_IN_TOP - L["gap_below_top"] - L["t"]
CBX = W + CB["gap"]          # 控制盒左边 x

parts: list[dict] = []


def box(name, group, x, y, z, w, d, h, color, why, opacity=1.0, hole_in=None, hole=None):
    """hole_in：这个零件穿过哪块板（要在那块板上开孔）；hole：开孔大小说明，不写就按零件外形；"board" 表示它就是被开孔的板。"""
    parts.append(dict(name=name, group=group, shape="box", x=x, y=y, z=z, w=w, d=d, h=h,
                      color=color, opacity=opacity, why=why, hole_in=hole_in, hole=hole))


def cyl(name, group, cx, cy, z, dia, h, color, why, opacity=1.0, axis="z", hole_in=None, hole=None):
    parts.append(dict(name=name, group=group, shape="cyl", cx=cx, cy=cy, z=z, dia=dia, h=h,
                      axis=axis, color=color, opacity=opacity, why=why, hole_in=hole_in, hole=hole))


# ================= 控制盒（窄高，贴在展示盒右侧板外，和展示盒一体） =================
box("控制盒（窄高 ABS 盒，贴在右侧板外）", "控制盒", CBX, 0, 0, CB["w"], CB["d"], CB["h"], "#d9d9d9",
    "竖着贴在展示盒右侧（双面胶或魔术贴，亚克力不打孔），前面和展示盒对齐，看起来是一体的。"
    "里面放控制板（ESP32 开发板 + MOS 驱动 + IO 扩展）、降压模块、气泵、蠕动泵；电子件都在箱外，远离水和高湿。侧面开散热孔。", opacity=0.35)
SCR_W, SCR_H = 43.3, 70.5   # 微雪 2.4inch LCD Module 外形 70.5×43.3mm，竖装（library/modules/display/waveshare-2in4-lcd.yaml）
SCR_Z = CB["h"] - SCR_H - 15
box("2.4 寸屏 240×320（控制盒正面上部，竖装）", "互动", CBX + (CB["w"] - SCR_W) / 2, -4, SCR_Z, SCR_W, 4, SCR_H, "#3355ff",
    "上面 240×240 的方形区域放表情，下面一条放时间、你和植物的温湿度、提醒。"
    "模块横放 70.5mm 比控制盒正面还宽，所以竖装。放在正面上部，坐着看更顺眼；不随前门开合。")
box("箱外温湿度传感器（控制盒正面下部，外侧）", "传感器", CBX + CB["w"] - 26, -10, 50, 22, 10, 15, "#ffd24d",
    "测你所在环境：提醒你加衣、喝水；控制系统用它判断换气能不能除湿、估算亚克力内壁温度。"
    "装在远离展示盒的一侧、伸出正面一点并开通风孔，减少箱体余热的影响。")
box("TVOC 传感器（控制盒正面下部，仅供参考）", "传感器", CBX + CB["w"] - 26, -10, 22, 22, 10, 12, "#ffd24d",
    "反映空气变差的趋势（香水、清洁剂、做饭）。读数不精确，显示时标注“仅供参考”。")
cyl("吹气口（控制盒正面左下）", "互动", CBX + 18, -10, 40, 14, 10, "#ff9f43",
    "对着这里轻轻吹一口气。管路：吹口 → 单向阀 → 冷凝瓶 → 过滤棉 → 沿展示盒后右角外侧上到顶板穿线孔 → 箱内循环风扇进风口旁。",
    axis="y")
box("气泵（控制盒内后部，垫减震泡棉）", "根区", CBX + 10, 140, 5, 50, 55, 40, "#6c757d",
    "噪音和发热留在箱外；气管从顶板穿线孔进箱，沿后右角下到水箱盖。")
box("12V 电源线入口（控制盒背面下部）", "控制盒", CBX + CB["w"] / 2 - 8, CB["d"], 15, 16, 8, 16, "#333333",
    "电源适配器的线不用圆口插头：从线缆固定头穿进控制盒，接到控制板的螺丝端子（KF301-5.0，标称 17A）。"
    "原因：5.5×2.5 圆口没有资料能过 5A 以上，而 PTC 启动时总电流可能到 8A。")
box("控制板（竖贴控制盒左壁，嘉立创打样 + 贴片）", "控制盒", CBX + 3, 20, 60, 18, 150, 100, "#2e7d32",
    "插 ESP32 开发板，焊 MOSFET、IO 扩展、螺丝端子、保险丝、蜂鸣器、降压模块。竖着贴在左壁（靠展示盒一侧），在两个泵的上方，离水管接口最远。")
box("硬件温控器（控制盒内后上部，尺寸占位）", "安全", CBX + 28, 140, 60, 38, 50, 30, "#ff4d4d",
    "独立于 ESP32：探头贴在加热垫上，超过 35°C 直接断开加热垫电源。具体型号未定，外形是占位尺寸。")
WP = P["water_pump"]
box("蠕动泵 12V（控制盒内前下部，正反转）", "根区", CBX + 10, 60, 5, 45, 70, 40, "#2f8f83",
    "只挤压硅胶管，营养液只碰管子，食品安全。正转：从桌边水瓶往水箱补水；反转：把旧营养液抽回水瓶。"
    "泵不转时会夹住管子，不会自己虹吸流水。方向由控制盒侧面的拨动开关切换，开关位置 ESP32 能读到。")
box("补水 / 排水方向开关（控制盒右侧面，四刀双掷）", "互动", CBX + CB["w"], 90, 110, 6, 20, 12, "#ff9f43",
    "两档：补水 / 排水。四组触点：两组给泵换向；一组在“补水”档把高水位浮球接进泵的开关信号、在“排水”档跳过浮球；一组给 ESP32 读档位。"
    "平时放在“补水”，程序只在这一档自动补水；拨到“排水”时屏幕要你确认才开始抽。")
cyl("水管接口 ×2（控制盒右侧面：去水箱 / 去水瓶）", "根区", CBX + CB["w"], 60, 30, 8, 10, "#88ccee",
    "一根沿展示盒后右角外侧上到顶板穿线孔，下到水箱底；一根通到桌边水瓶。都用食品级硅胶管 + 快插接头。", axis="x")
BT = WP["bottle"]
box("桌边水瓶约 5L（不属于整机）", "外部", CBX + CB["w"] + 40, 20, 0, BT["w"], BT["d"], BT["h"], "#9ad0c2",
    "食品级、深色带盖（防藻）。补水时装清水或半浓度营养液；整箱换营养液时，先把瓶子倒空，再反转泵把旧液抽进来。", opacity=0.3)

# ================= 展示盒 =================
box("密度板底板 12mm（展示盒自带，不打孔）", "箱体", 0, 0, 0, W, D, TW, "#c8a273",
    "不打任何孔：漏水时水不会顺着孔泡坏密度板。内侧刷 2 遍防水漆（MDF 遇水会膨胀）。")
box("密度板顶板 12mm（展示盒自带，所有开孔都在这里）", "箱体", 0, 0, H - TW, W, D, TW, "#c8a273",
    "开孔：灯板散热片、排气风扇、进气管、后右角一个穿线孔（所有线和管从这里进出，用硅胶塞密封）。"
    "孔壁刷防水漆（顶部湿气大）。原装饰灯拆掉或留作夜灯。", hole_in="wood_top", hole="board")
box("前门（单层亚克力 2.5mm，合页单开门）", "箱体", 0, -TA, Z_IN_BOTTOM, W, TA, Z_IN_TOP - Z_IN_BOTTOM, "#9fd3ff",
    "看植物、摄像头拍照透过它。循环风扇的暖风对着它吹，湿度 ≤70% 时冬天不起雾（sim/out/thermal_report.md）。"
    "摸植物、授粉、换水都开这扇门。下部外侧贴黑膜挡住水箱。", opacity=0.15)
box("前门下部黑膜", "箱体", 0, -TA - 0.5, Z_IN_BOTTOM, W, 0.5, Z_LID_TOP - Z_IN_BOTTOM, "#222222",
    "挡住水箱和根部，外观整洁。", opacity=0.8)
for name, x, y, w, d in [("左侧板", 0, 0, TA, D), ("右侧板", W - TA, 0, TA, D), ("后板", 0, D - TA, W, TA)]:
    box(f"{name}（亚克力 2.5mm，不贴保温）", "箱体", x, y, Z_IN_BOTTOM, w, d, Z_IN_TOP - Z_IN_BOTTOM, "#9fd3ff",
        "四面都透明。有循环风扇、湿度 ≤70% 时这一面也不起雾。", opacity=0.12)
box("后板内侧 1cm 网格纸", "箱体", TA, D - TA - 0.5, Z_LID_TOP, W - 2 * TA, 0.5, 200, "#f4f4f4",
    "白色网格：摄像头测株高的标尺，也反光补光。", opacity=0.5)

# ================= 根区 =================
box(f"12V 加热垫（约 {HT['pad_w']}W，直接贴在底板上）", "根区", CX - 75, CY - 75, Z_IN_BOTTOM, 150, 150, P["heat_stack"]["pad"],
    "#e0603a", "只管根温（营养液约 21°C）。热量主要往上进营养液；往下穿过 12mm 密度板只散约 2W。"
    "串联 35°C 硬件温控器 + 温度保险丝，密度板不会过热。电线沿后右角上到顶板穿线孔。")
for i, (sx, sy, sw, sd) in enumerate([(CX - R["w"] / 2 - 6, CY - 40, 4, 80), (CX + R["w"] / 2 + 2, CY - 40, 4, 80)]):
    box(f"限位条 {i + 1}（硅胶条，粘在底板上）", "根区", sx, sy, Z_IN_BOTTOM, sw, sd, 8, "#a0815c",
        "水箱从前门推进去就在正中间，不会滑。不用打孔、不用拧螺丝。")
box("水箱（食品级 PP，不透光）", "根区", CX - R["w"] / 2, CY - R["d"] / 2, Z_RES, R["w"], R["d"], R["h"], "#3a3a3a",
    "食品级 PP（底部标 5），黑色或深色防藻。底要平，紧贴加热垫。和盖子、植物一起是一个整体：开前门整个端出来换水、清洗。",
    opacity=0.55)
box("营养液", "根区", CX - R["w"] / 2 + 3, CY - R["d"] / 2 + 3, Z_RES + 3, R["w"] - 6, R["d"] - 6, R["fill_h"], "#4f9bd9",
    "液面距定植杯底留空气层；幼苗期液面高、成株期液面低（根上部吸氧）。", opacity=0.45)
box("水箱盖 = 隔板（开定植孔、育苗孔、小孔）", "根区", CX - R["w"] / 2, CY - R["d"] / 2, Z_RES + R["h"], R["w"], R["d"], R["lid_t"],
    "#1a1a1a", "盖严：挡光防藻，也挡住营养液表面的蒸发（湿度来源之一）。PP 盖用开孔器或烙铁开孔，不会裂。", hole_in="lid", hole="board")
cyl("气石", "根区", CX + 60, CY + 60, Z_RES + 5, 25, 15, "#cccccc",
    "气泡给根供氧，同时带动水循环，水温、养分均匀。", hole_in="lid", hole="Ø6 气管孔")
cyl("水温探头（不锈钢防水 DS18B20）", "根区", CX - 70, CY + 60, Z_RES + 20, 6, R["h"], "#ffd24d",
    "测根区水温，加热垫闭环控制。不锈钢外壳，食品安全。", hole_in="lid", hole="Ø7 探头孔（按探头实际直径）")
box("低水位浮球（PP）", "根区", CX - 85, CY - 85, Z_RES + 60, 20, 20, 30, "#ffd24d",
    "缺水：报警、停止加热防干烧，提醒补水。选 PP 浮球，不选黄铜（可能含铅）。", hole_in="lid", hole="浮球螺纹杆孔（按到货尺寸）")
HIGH_Z = Z_RES + 3 + R["fill_h"] - 15
box("高水位浮球（PP，防溢出）", "安全", CX - 85, CY - 60, HIGH_Z, 20, 20, 30, "#ff4d4d",
    "液面到满水位就断开。干簧触点只能过小电流（0.5A），所以不串泵电源，而是串在泵 MOSFET 的栅极信号里：浮球断开，泵就停，程序出错也不会溢出；ESP32 同时读这个信号知道水满了。", hole_in="lid", hole="浮球螺纹杆孔（按到货尺寸）")
cyl("触摸电极（316 不锈钢丝）", "互动", CX + 20, CY - 20, Z_RES + 10, 3, R["fill_h"] + 30, "#c0c0c0",
    "营养液和植物都导电：摸植物时电容变化，ESP32 触摸引脚检测到。用 316 不锈钢，不用铜（铜离子对植物有毒）。", hole_in="lid", hole="Ø2 电极孔")
cyl("手动加水口（水箱盖前方，带盖，备用）", "根区", CX - 60, CY - 80, Z_RES + R["h"], 20, 12, "#88ccee",
    "备用：泵坏了或第一次加液时，开前门从这里倒。", hole_in="lid")
cyl("补水 / 排水管（食品级硅胶，从盖子伸到箱底）", "根区", CX + 85, CY + 85, Z_RES + 5, 8, Z_IN_TOP - Z_RES - 5, "#88ccee",
    "一根管子两用：泵正转时往水箱补水，反转时从箱底把旧液抽干。沿后右角上到顶板穿线孔，再到控制盒。拿出水箱前先拔开快插接头。", hole_in="lid", hole="Ø8 管孔")
box("漏水检测（底板上，水箱旁）", "安全", 20, 20, Z_IN_BOTTOM, 40, 20, 2, "#ff4d4d",
    "水箱漏水时报警并切断加热。底板没有孔，漏的水留在箱底，及时擦干即可。")

# ================= 植物 =================
cyl("定植杯 2 寸（正中心）", "植物", CX, CY, Z_LID_TOP - P["net_cup"]["h"], P["net_cup"]["d"], P["net_cup"]["h"], "#555555",
    "正对灯板中心，光照最均匀。", hole_in="lid", hole="按定植杯杯沿下方外径（到货量）")
cyl("育苗孔（扦插 / 备用苗）", "植物", CX + 70, CY - 65, Z_LID_TOP - 30, P["nursery_hole"]["d"], 30, "#777777",
    "放小海绵块：剪下健康侧芽插进去，泡在同一箱营养液里一两周生根；平时放一棵备用苗。", hole_in="lid")
pmax = P["plant"]["max_height"]
cyl("Micro-Tom 成株包络（约 25cm 高）", "植物", CX, CY, Z_LID_TOP, P["plant"]["max_width"], pmax, "#5cb85c",
    "检查空间：最大高度、宽度不能碰到灯和侧壁。", opacity=0.25)
cyl("引导线（吊绳）", "植物", CX, CY, Z_LID_TOP, 2, Z_LAMP_BOTTOM - Z_LID_TOP, "#ffffff",
    "从灯板旁的挂钩垂到定植杯，主茎绕着往上长，挂果后不倒。")
box("振动马达（挂钩处）", "互动", CX - 8, CY + 105, Z_LAMP_BOTTOM - 12, 16, 16, 10, "#b36bff",
    "振动顺着吊绳传到整株：人不在时自动授粉。")

# ================= 光、气流、加热、箱内传感器、摄像头 =================
box("LED 植物灯板（挂在顶板下，散热片穿出顶板）", "光", CX - L["w"] / 2, CY - L["d"] / 2, Z_LAMP_BOTTOM, L["w"], L["d"], L["t"],
    "#fff2a8", "固定高度，苗小时调暗。散热片从顶板开孔穿出，大部分热量留在箱外。", hole_in="wood_top", hole="散热片外形每边加 5mm（灯到货后量）")
FAN_Y = D - TA - 25
box("循环风扇 40mm（后左低处，斜对前门吹）", "气流", 12, FAN_Y, Z_LID_TOP + 30, 40, 15, 40, "#7fd1b9",
    "常开低速：吹前门内壁防雾、温度均匀、轻摇植株让茎更壮；吹气口的 CO₂ 在它进风侧，马上混匀。"
    "和 PTC 装在同一个小支架上，支架用硅胶条粘在底板上，不打孔。")
box(f"暖风 PTC 恒温发热片（约 {HT['ptc_w']}W，风扇出风口前）", "加热", 12, FAN_Y - 12, Z_LID_TOP + 30, 40, 10, 40, "#ff7043",
    "冷了就开：风扇吹过 PTC 变成暖风，暖空气、也吹暖前门防雾。PTC 到一定温度会自己限流，比电热丝安全。"
    "固件保证“PTC 开时风扇一定开”；另串温度保险丝。可选现成的“12V PTC 暖风模块”（风扇和发热片一体，第 4 步查）。")
box("排气风扇 40mm（顶板后右）", "气流", W - 60, D - 60, H - TW, 40, 40, TW, "#7fd1b9",
    "湿度或 CO₂ 过高时运行。热湿空气往上走，从顶部排出最顺。", hole_in="wood_top")
cyl("进气管（顶板前左开孔，管子伸到箱内下部）", "气流", 25, 25, Z_LID_TOP + 10, 20, Z_IN_TOP - Z_LID_TOP - 10 + TW, "#7fd1b9",
    "排气时房间空气从这里进。管口在箱内下部，进来的冷空气先经过风扇和 PTC 被加热，不会直接从顶部短路到排气扇。"
    "管口塞过滤棉，平时用盖子堵住保持密封。", opacity=0.6, hole_in="wood_top")
box("穿线孔 + 硅胶塞（顶板后右角）", "箱体", W - 35, D - 25, H - TW, 25, 20, TW, "#555555",
    "所有线（加热垫、PTC、风扇、传感器）和管（气管、吹气管、排水管）从这一个孔进出，沿后右角整齐走下来，藏在植物后面。",
    hole_in="wood_top")
box("箱内温湿度 + CO₂ 传感器（吊在顶板下，冠层高度）", "传感器", W - 55, CY - 20, Z_LID_TOP + 200, 40, 40, 50, "#ffd24d",
    "用硬线从顶板吊下来，位于冠层高度、右前方；带孔遮光罩防灯直射；离吹气口和暖风最远，测到的是混合后的空气。", hole_in="wood_top", hole="Ø4 吊线孔")
CAM_Z = H + 5
CAM_W, CAM_D, CAM_H = 21, 15, 17.8   # XIAO ESP32S3 Sense 带摄像头板（library/modules/camera/xiao-esp32s3-sense.yaml）
box("支架（顶板前沿，3D 打印）", "箱体", CX - 20, -40, H, 40, 40, 5, "#999999",
    "固定在顶板上，不连前门：开门时门从下方转过，摄像头角度不变。")
box("摄像头 XIAO ESP32S3 Sense（支架前端，前门上方）", "传感器", CX - CAM_W / 2, -55, CAM_Z, CAM_W, CAM_D, CAM_H, "#ffd24d",
    "自带 ESP32，自己连 Wi-Fi 上传，只拉一根 5V 线。向下约 35° 透过前门拍整株和后板网格；遮光罩防反光；在箱外，避开高湿。")


# ================= 检查 =================
def checks() -> list[tuple[str, bool, str]]:
    res = []
    plant_top = Z_LID_TOP + pmax
    gap = Z_LAMP_BOTTOM - plant_top
    res.append(("植株顶到灯的距离", gap >= L["min_clearance"], f"{gap:.0f} mm（要求 ≥ {L['min_clearance']} mm）"))
    inner_w = W - 2 * TA
    side = (inner_w - R["w"]) / 2
    res.append(("水箱放得进展示盒、能从前门拿出", side >= 10, f"水箱两侧各留 {side:.1f} mm（限位条 4mm）"))
    pside = (inner_w - P["plant"]["max_width"]) / 2
    res.append(("植株不碰侧壁", pside >= 10, f"单侧余量 {pside:.0f} mm"))
    liquid_top = Z_RES + 3 + R["fill_h"]
    cup_bottom = Z_LID_TOP - P["net_cup"]["h"]
    res.append(("液面位置合适（杯底最多浸入 20mm）", liquid_top <= cup_bottom + 20,
                f"液面 {liquid_top:.0f} mm，杯底 {cup_bottom:.0f} mm"))
    vol = (R["w"] - 6) * (R["d"] - 6) * R["fill_h"] / 1e6
    res.append(("营养液 4–5 L", 4.0 <= vol <= 5.5, f"{vol:.1f} L"))
    margin = (CB["w"] - SCR_W) / 2
    res.append(("屏幕放得进控制盒正面", margin >= 5 and SCR_Z >= 70,
                f"屏幕两侧各留 {margin:.1f} mm；屏幕底边离桌面 {SCR_Z:.0f} mm（下面是吹气口和箱外传感器）"))
    res.append(("摄像头在前门之上（开门不碰）", CAM_Z >= H, f"摄像头底 {CAM_Z:.0f} mm ≥ 箱顶 {H:.0f} mm"))
    tube_end = Z_RES + 5
    res.append(("补水 / 排水管伸到箱底（能抽干）", tube_end - Z_RES <= 10, f"管口离箱底 {tube_end - Z_RES:.0f} mm"))
    stop_z = HIGH_Z + 15   # 浮球中点附近断开
    res.append(("高水位浮球的断开点不超过液面上限（杯底浸入 ≤20mm）", stop_z <= cup_bottom + 20,
                f"断开点约 {stop_z:.0f} mm ≤ 上限 {cup_bottom + 20:.0f} mm"))
    holes = {p.get("hole_in") for p in parts if p.get("hole_in")}
    bad = holes - {"wood_top", "lid"}
    res.append(("只在顶板和水箱盖上开孔（亚克力、底板都不打孔）", not bad,
                "开孔位置：" + "、".join(sorted(holes)) if not bad else "违规：" + "、".join(sorted(bad))))
    extra = [p["name"] for p in parts if p["group"] in ("保温", "底座")]
    res.append(("不加额外的板子", not extra, "无保温板、无底座" if not extra else "、".join(extra)))
    res.append(("整机外形（含控制盒、摄像头）", True, f"约 {W + CB['gap'] + CB['w'] + 15:.0f} × {D + 55:.0f} × {H + 45:.0f} mm（含水管接口、摄像头支架；不含桌边水瓶）"))
    return res


def main() -> int:
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    results = checks()
    data = {"params": P, "parts": parts, "checks": [dict(name=n, ok=o, detail=d) for n, o, d in results]}
    try:
        import assembly                     # 第 6 步：分步装配数据（需要 pyyaml）
        data["assembly"] = assembly.viewer_data(parts)
    except ImportError:
        data["assembly"] = []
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
