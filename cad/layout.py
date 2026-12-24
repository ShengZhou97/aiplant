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
_BUS_I0 = len(parts)
box("控制盒 · 番茄巴士（3D 打印，停在展示盒右边）", "控制盒", CBX, 0, 0, CB["w"], CB["d"], CB["h"], "#e8553f",
    "车头朝用户，挡风玻璃是屏幕，车灯和喇叭是 3 个按键，车尾是品字插座（整机唯一一根电源线）。"
    "里面放控制板、气泵、蠕动泵和明纬电源（阻燃隔仓）；电子件都在箱外，远离水和高湿。右侧窗是散热百叶。外形见 docs/enclosure-bus-sketch.png。", opacity=0.35)
SCR_W, SCR_H = 70.3, 42.72  # 金逸晨 2.4 寸 GMT024 外形 42.72×70.30mm，横装（控制盒改 AG1520 后高 150，竖装会压到下面的传感器）（library/modules/display/gmt024-st7789.yaml）
SCR_Z = 58.0   # 和 cad/parts/bus.py 一致：挡风玻璃位置，可视区左右居中
SCR_X = 21.82  # 模块左边离巴士左侧（排针在右，可视区偏排针 3mm，所以模块往左挪）
box("2.4 寸屏 320×240（巴士挡风玻璃，横装）", "互动", CBX + SCR_X, -4, SCR_Z, SCR_W, 4, SCR_H, "#3355ff",
    "上面 240×240 的方形区域放表情，下面一条放时间、你和植物的温湿度、提醒。"
    "模块横放 70.5mm 比控制盒正面还宽，所以竖装。放在正面上部，坐着看更顺眼；不随前门开合。")
box("箱外温湿度传感器（AHT30 模块，车头格栅右边的小隔间）", "传感器", CBX + 67.4, 4.5, 8, 10.2, 3.4, 15.7, "#ffd24d",   # 2026-12-18 人拍照：AHT30 10.2×15.7
    "测你所在环境：提醒你加衣、喝水；控制系统用它判断换气能不能除湿、估算亚克力内壁温度。"
    "装在远离展示盒的一侧、伸出正面一点并开通风孔，减少箱体余热的影响。")
box("TVOC 传感器（GY-SGP41 模块，车头格栅右边的小隔间，仅供参考）", "传感器", CBX + 79.4, 4.5, 8, 11.0, 3.4, 12.7, "#ffd24d",   # 2026-12-18 人拍照：11×12.7
    "反映空气变差的趋势（香水、清洁剂、做饭）。读数不精确，显示时标注“仅供参考”。")
cyl("吹气口（巴士的嘴：车头格栅中间 Ø8）", "互动", CBX + 60, -10, 20, 12, 10, "#ff9f43",
    "对着这里轻轻吹一口气。管路：吹口 → 单向阀 → 冷凝瓶 → 过滤棉 → 沿展示盒后右角外侧上到顶板穿线孔 → 箱内循环风扇进风口旁。",
    axis="y")
box("气泵（巴士里前下，侧放，垫减震泡棉）", "根区", CBX + 33, 24, 2.5, 37, 75, 55, "#6c757d",   # 2026-12-18 人实测 75×55×37
    "噪音和发热留在箱外；气管从顶板穿线孔进箱，沿后右角下到水箱盖。")
# 2026-12-18 人说：出气口在端面中间，和电源线不在同一头 → 出气嘴朝车尾（尺寸没量，按 Ø6 × 8 画）
cyl("气泵出气嘴（朝车尾，接增氧止回阀）", "根区", CBX + 51.5, 24 + 75, 2.5 + 27.5, 6, 8, "#6c757d",
    "出气口在端面中间、和电源线不在同一头。出来接增氧止回阀，再从车尾线缆出口出去。", axis="y")
# 止回阀 ×2（人实测 82 长，中间 Ø20 × 57，两头 Ø14 × 12.5）：平躺在气泵上面，沿车长方向，和气泵一起被扎带绑住
for _n, _x, _why in (("止回阀（增氧，箭头朝车尾）", 43.0, "泵停的时候，水箱里的水会顺着气管倒流回气泵，止回阀把它挡住。"),
                     ("止回阀（吹气，箭头朝车顶）", 63.5, "防止箱里的空气、计泡器里的水倒流回吹嘴。")):
    cyl(_n, "互动" if "吹气" in _n else "根区", CBX + _x, 21, 58, 20, 82, "#cfd8dc", _why + "平躺在气泵上面，和气泵一起被两根扎带绑住。", axis="y")
box("车顶通气管（3D 打印，夹住计泡器）", "互动", CBX + 49, 40, 150, 22, 40, 4, "#e8553f",
    "像越野车的通气管：底座两根插销插进车顶前面的小孔 + VHB；C 形夹前面开口，吹气时看得见计泡器冒泡；背后的槽藏回气管。")
parts[-1]["mesh"] = dict(origin=(CBX, 0, 0), pieces=[dict(stl="cad/out/bus/snorkel.stl", color="#e8553f")])
# 2026-12-18 人定：计泡器放车外，车顶前面竖着，像越野车的通气管（人实测：总长 50，中间 Ø14.5 × 25，两头 12.5）
cyl("计泡器（车顶“通气管”里，吹气时看得见冒泡）", "互动", CBX + 60, 50, 150 + 4, 14.5, 50, "#bde0fe",
    "吹气路线：吹嘴 → 止回阀 → 从车顶 Ø10 孔上来进计泡器下口 → 冒泡 → 上口出来，管子沿通气管背后的槽回到车里 → 车尾线缆出口 → 竖线槽 → 箱内。"
    "呼气里的水汽凝在瓶底，积水别超过一半：从夹子里拔出来倒掉。", opacity=0.6)
PSU_W, PSU_D, PSU_H = 30, 129, 97   # 明纬 LRS-100-12 129×97×30mm，竖立（hardware/bom.yaml psu-12v）
box("漏水检测比较器小板（巴士里，VHB 贴电源隔仓墙左面）", "安全", CBX + 71, 106, 60, 7, 60, 16, "#ff4d4d",   # 2026-12-19 人选 B；照片量：板 32×15，连两头排针和杜邦线约 60
    "LM393 比较器小板放在巴士里最干燥的地方，蓝色旋钮调灵敏度，打开车顶就能拧。3 根线插控制板 J13（VCC 读数时才通电、GND、DO）；"
    "另 2 根线接箱底的探头板：走车尾线缆出口 → 竖线槽 → 穿线孔 → 后右角下到底板。贴在隔仓墙左面（低压那一面），不碰 220V。")
box("蜂鸣器（MH-FMG 模块，车头格栅左边：喇叭声从巴士的嘴里出来）", "互动", CBX + 42 + 6 - 33.2, 2.5, 20 - 6.55, 33.2, 9.5 + 1.6, 13.1, "#b36bff",   # 2026-12-18 人拍照：板 33.2×13.1，蜂鸣器 Ø12
    "2026-12-12 人定放进巴士。Ø12 有源蜂鸣器压进前壁内侧的圆座，对着格栅的 3 条缝。模块尺寸按到货实物改。")
box("明纬 LRS-100-12 电源（巴士里，竖立贴右壁后部，阻燃隔仓）", "控制盒", CBX + 83.75, 28, 12.5, PSU_W, PSU_D, PSU_H, "#9e9e9e",
    "2026-12-12 人定放进巴士：整机只有车尾一根品字电源线。隔仓用阻燃材料，底部垫高约 10mm 防漏水；外侧对着右侧窗百叶散热。"
    "12V 线不用圆口插头，直接接控制板的螺丝端子（KF301-5.0，标称 17A）：5.5×2.5 圆口没有资料能过 5A 以上，而 PTC 启动时总电流可能到 8A。")
box("品字插座（巴士车尾，带开关和保险丝）", "控制盒", CBX + 84.65, CB["d"], 60.2, 28.2, 6, 47.6, "#333333",
    "开孔 28.2×47.6mm，卡扣安装（docs/purchase/datasheet/品字插座.jpg）。在电源隔仓背面，220V 线只在隔仓里走。")
box("控制板（竖贴控制盒左壁，嘉立创打样 + 贴片）", "控制盒", CBX + 8.5, 24, 30, 18, 150, 100, "#2e7d32",
    "插 ESP32 开发板，焊 MOSFET、IO 扩展、螺丝端子、保险丝、蜂鸣器、降压模块。竖着贴在左壁（靠展示盒一侧），在两个泵的上方，离水管接口最远。")
WP = P["water_pump"]
cyl("蠕动泵电机 293KC 12V（巴士车尾里，Ø31×45）", "根区", CBX + 60, CB["d"] - 2.5 - 51, 34, 31, 51, "#2f8f83",
    "2026-12-18 人定：电机在车里、泵头在车外。电机从车尾的 Ø34 孔插进来，安装板贴在车尾外面，两颗 M3 螺丝 + 车里螺母（孔距 50，泵头摆正时两孔上下一条竖线，photo/蠕动泵水管横着安装孔竖着）。"
    "正转：从桌边水瓶往水箱补水；反转：把旧营养液抽回水瓶。泵不转时会夹住管子，不会自己虹吸。方向由控制盒侧面的拨动开关切换，ESP32 能读到档位。", axis="y")
box("蠕动泵泵头（巴士车尾外面，透明，看得见水）", "根区", CBX + 60 - 16.5, CB["d"], 34 - 16.5, 33, 36, 33, "#88ccee",
    "泵头和两根管接头都在车外：一眼看到水在不在走；万一泵管漏水，滴在车外桌面上，不会进车里的电路和 220V 隔仓。"
    "只挤压硅胶管，营养液只碰管子，食品安全。2026-12-18 按正面照量：泵壳 Ø33；两个管口朝竖线槽，伸到离电机轴 26.5（±2–3），插进线槽第 1 段盖板的缺口；厚 36 按商品页估，待量。", opacity=0.7)
box("补水 / 排水方向开关（控制盒右侧面靠前，四刀双掷）", "互动", CBX + CB["w"], 13, 66, 6, 20, 12, "#ff9f43",
    "两档：补水 / 排水。四组触点：两组给泵换向；一组在“补水”档把高水位浮球接进泵的开关信号、在“排水”档跳过浮球；一组给 ESP32 读档位。"
    "平时放在“补水”，程序只在这一档自动补水；拨到“排水”时屏幕要你确认才开始抽。")
box("蠕动泵管口 ×2（朝竖线槽，插进盖板缺口）", "根区", CBX + 60 - 26.5, CB["d"] + 8, 34 - 12.6 - 4, 10, 20, 25.2 + 8, "#ffd35a",
    "泵头侧面两个管口（上下各一），2026-12-18 按正面照量，离电机轴 26.5（±2–3）。伸进竖线槽第 1 段盖板下部的缺口，管子直接进槽。", opacity=0.8)
cyl("水管 ×2（从泵头直接接出：去水箱 / 去水瓶）", "根区", CBX + 25, CB["d"] + 18, 34, 8, 10, "#88ccee",
    "泵头两个管口直接接食品级硅胶管：一根进巴士后面的线槽，上到顶板穿线孔，下到水箱底；一根通到桌边水瓶。"
    "水全在车外，220V 在车尾右边的隔仓里。管口朝竖线槽，管子直接进槽：一根往上去水箱，一根从槽底下去水瓶。", axis="x")
box("线缆出口（车尾左上，扎带固定）", "控制盒", CBX + 12, CB["d"], 68, 28, 6, 46, "#333333",
    "2026-12-12 人定：所有去展示盒的线和管都从车尾出来——约 13 根线（摄像头、箱内温湿度、CO₂、水温、两个浮球 / 漏水、触摸、灯、两个风扇、加热垫、PTC、振动马达）和 3 根管（营养液、气泵、吹气）。"
    "出口用 3D 打印压线夹夹住，拉线时力不传到控制板插座。线在巴士里直接插在控制板上，出口不加插头：要拆巴士就打开车顶拔板上的插头。")
# 巴士站在 4 个 10mm 肉垫脚上：车底板离桌面 paw_h，上面这些巴士里的零件整体抬高（坐标都是“车底板 = 0”写的）
for _p in parts[_BUS_I0:]:
    _p["z"] += CB["paw_h"]
_bus = parts[_BUS_I0]
_bus["mesh"] = dict(origin=(CBX, 0, CB["paw_h"]), pieces=[dict(stl=f"cad/out/bus/{n}.stl", color=c) for n, c in
                    (("body", "#e8553f"), ("roof", "#e8553f"), ("ear_left", "#e8553f"), ("ear_right", "#e8553f"), ("tail", "#e8553f"),
                     ("carrier", "#4a4a4a"), ("bay_lid", "#4a4a4a"), ("calyx", "#3f8f3a"),
                     ("paw_1", "#5a2b22"), ("paw_2", "#5a2b22"), ("paw_3", "#5a2b22"), ("paw_4", "#5a2b22"))])
_bus["opacity"] = 0.15
CC = P["cable_channel"]
CC_X, CC_Y = CC["inner_x"] + 2 * CC["wall"], CC["inner_y"] + 2 * CC["wall"]
box("竖线槽（3D 打印，贴在展示盒右侧板外、巴士后面）", "控制盒", W, CB["d"] + 3, 0, CC_X, CC_Y, H, "#e8553f",
    "从巴士车尾接住线束，沿展示盒右侧板外竖直上到顶，翻过顶板边进穿线孔。双面胶贴，不打孔；颜色和巴士一样，看不到散线。冬天贴 XPS 时，右侧那块在这里也要让开。"
    "cad/parts/cable_trough.py：3 段 U 槽 + 3 块卡扣盖板 + 顶上弯头（罩住穿线孔）。"
    "2026-12-18 内宽 22 → 30（4 芯线实测 6.3）；做成车站的站牌杆，顶上朝前挂“番茄站”站牌。", opacity=0.15)
parts[-1]["mesh"] = dict(origin=(0, 0, 0), pieces=[dict(stl=f"cad/out/cable_trough/{n}.stl", color=c) for n, c in
                         [(n, "#e8553f") for n in ("seg1", "seg2", "seg3", "cover1", "cover2", "cover3", "elbow")] + [("stop_sign", "#ffd35a")]])
BT = WP["bottle"]
box("桌边水桶 8L 黑色（不属于整机）", "外部", CBX + CB["w"] + 40, 20, 0, BT["w"], BT["d"], BT["h"], "#9ad0c2",
    "食品级、深色带盖（防藻）。补水时装清水或半浓度营养液；整箱换营养液时，先把瓶子倒空，再反转泵把旧液抽进来。", opacity=0.3)

# ================= 展示盒 =================
box("密度板底板 12mm（展示盒自带，不打孔）", "箱体", 0, 0, 0, W, D, TW, "#c8a273",
    "不打任何孔：漏水时水不会顺着孔泡坏密度板。内侧刷 2 遍防水漆（MDF 遇水会膨胀）。")
TOP_OX, TOP_OY = (W - P["box"]["top_w"]) / 2, (D - P["box"]["top_d"]) / 2   # 顶板比亚克力外框大，居中（2026-12-17 实测 265）
box("密度板顶板 12mm（展示盒自带，所有开孔都在这里）", "箱体", TOP_OX, TOP_OY, H - TW, P["box"]["top_w"], P["box"]["top_d"], TW, "#c8a273",
    "开孔：灯板散热片、排气风扇、进气管、后右角一个穿线孔（所有线和管从这里进出，用硅胶塞密封）。"
    "孔壁刷防水漆（顶部湿气大）。原装饰灯拆掉或留作夜灯。", hole_in="wood_top", hole="board")
box("前门（单层亚克力 2.5mm，合页单开门）", "箱体", 0, -TA, Z_IN_BOTTOM, W, TA, Z_IN_TOP - Z_IN_BOTTOM, "#9fd3ff",
    "看植物、摄像头拍照透过它。循环风扇的暖风对着它吹，湿度 ≤70% 时冬天不起雾（sim/out/thermal_report.md）。"
    "摸植物、授粉、换水都开这扇门。下部外侧贴黑膜挡住水箱。", opacity=0.15)
box("前门下部黑膜", "箱体", 0, -TA - 0.5, Z_IN_BOTTOM, W, 0.5, Z_LID_TOP - Z_IN_BOTTOM, "#222222",
    "挡住水箱和根部，外观整洁。", opacity=0.8)
# 前门磁吸（2026-12-17 人定：门往左开，右上、右下各一对 Ø8×2 钕磁铁；cad/parts/door_catch.py）
DC = P["prints"]["door_catch"]
_dy_seat = DC["vhb_t"] + DC["cup_base"] + DC["mag_t"] + DC["gap"]
for _k, _zc, _top in (("上", DC["top_z"], True), ("下", DC["bot_z"], False)):
    _bw, _bd, _bh = DC["block"]
    _z0 = Z_IN_TOP - _bh if _top else Z_IN_BOTTOM
    box(f"门磁座·{_k}（3D 打印，箱内右前角）", "箱体", W - TA - _bw, _dy_seat, _z0, _bw, _bd, _bh, "#e8553f",
        "嵌一颗 Ø8×2 钕磁铁，正面朝门；右面贴侧板、" + ("上面贴顶板底面" if _top else "下面贴底板") + "，都用 VHB，不打孔。", opacity=0.3)
    parts[-1]["mesh"] = dict(origin=(0, 0, 0), pieces=[dict(stl=f"cad/out/door_catch/seat_{'top' if _top else 'bottom'}.stl", color="#e8553f")])
    box(f"门磁杯·{_k}（3D 打印，贴门内面）", "箱体", DC["mag_x"] - DC["cup_d"] / 2, DC["vhb_t"], _zc - DC["cup_d"] / 2, DC["cup_d"], DC["cup_base"] + DC["mag_t"], DC["cup_d"], "#e8553f",
        "嵌一颗 Ø8×2 钕磁铁，VHB 贴在门内面；门关上时和门磁座的磁铁隔 0.5mm 吸住，门贴平门框。", opacity=0.3)
    parts[-1]["mesh"] = dict(origin=(0, 0, 0), pieces=[dict(stl=f"cad/out/door_catch/cup_{'top' if _top else 'bottom'}.stl", color="#e8553f")])
for name, x, y, w, d in [("左侧板", 0, 0, TA, D), ("右侧板", W - TA, 0, TA, D), ("后板", 0, D - TA, W, TA)]:
    box(f"{name}（亚克力 2.5mm，不贴保温）", "箱体", x, y, Z_IN_BOTTOM, w, d, Z_IN_TOP - Z_IN_BOTTOM, "#9fd3ff",
        "四面都透明。有循环风扇、湿度 ≤70% 时这一面也不起雾。", opacity=0.12)
box("后板内侧 1cm 网格纸", "箱体", TA, D - TA - 0.5, Z_LID_TOP, W - 2 * TA, 0.5, 200, "#f4f4f4",
    "白色网格：摄像头测株高的标尺，也反光补光。", opacity=0.5)

# ================= 根区 =================
PAD_Y = CY - 75 + P["heat_stack"]["pad_shift_back"]      # 2026-12-12 往后挪 35mm，后边露出一条贴 KSD301 和保险丝
box(f"12V 加热垫（约 {HT['pad_w']}W，直接贴在底板上，往后挪 35mm）", "根区", CX - 75, PAD_Y, Z_IN_BOTTOM, 150, 150, P["heat_stack"]["pad"],
    "#e0603a", "只管根温（营养液约 21°C）。热量主要往上进营养液；往下穿过 12mm 密度板只散约 2W。"
    "串联 KSD301 温控开关（40°C 断开）和温度保险丝 U18（86°C 熔断），都不经过 ESP32。电线沿后右角上到顶板穿线孔。")
box("KSD301 温控开关 + 温度保险丝 U18（贴在加热垫后边露出的那条上）", "安全", CX - 30, PAD_Y + 150 - 20, Z_IN_BOTTOM + P["heat_stack"]["pad"], 60, 16, 12, "#ff4d4d",
    "2026-12-12 人定：加热垫往后挪 35mm，后边露出水箱底约 24mm 的一条。KSD301 和 U18 并排贴在这条上：抹导热硅脂、耐高温铝箔胶带压住。水箱压不到，从前门看不到。")
# 2026-12-19 人发现桶底前面站在底板上、后面站在加热垫上 → 打印水箱底托垫平，外边带限位墙（替代原来的两段硅胶限位条）
_tt = json.loads((HERE / "out/tank_tray/info.json").read_text(encoding="utf-8"))["文件"]["tray"]["包围盒"]
box("水箱底托（3D 打印 PETG，套在加热垫外面）", "根区", _tt[0], _tt[1], Z_IN_BOTTOM, _tt[3] - _tt[0], _tt[4] - _tt[1], _tt[5], "#e8553f",
    "U 形薄板，厚 = 加热垫 2.1：桶底悬在加热垫外面的前边和左右两边垫平，桶平平地坐着。外边的矮墙挡住桶不左右滑，"
    "后角挡块让桶推到底就停（不压 KSD301 / 保险丝），前面敞开好端出来。前左角有窗口放漏水探头板。")
parts[-1]["mesh"] = dict(origin=(0, 0, Z_IN_BOTTOM), pieces=[dict(stl="cad/out/tank_tray/tray.stl", color="#e8553f")])
box("水箱（食品级 PP，不透光）", "根区", CX - R["w"] / 2, CY - R["d"] / 2, Z_RES, R["w"], R["d"], R["h"], "#3a3a3a",
    "食品级 PP（底部标 5），黑色或深色防藻。底要平，紧贴加热垫。和盖子、植物一起是一个整体：开前门整个端出来换水、清洗。",
    opacity=0.55)
box("营养液", "根区", CX - R["w"] / 2 + 3, CY - R["d"] / 2 + 3, Z_RES + 3, R["w"] - 6, R["d"] - 6, R["fill_h"], "#4f9bd9",
    "液面距定植杯底留空气层；幼苗期液面高、成株期液面低（根上部吸氧）。", opacity=0.45)
box("水箱盖 = 隔板（开定植孔、育苗孔、小孔）", "根区", CX - R["w"] / 2, CY - R["d"] / 2, Z_RES + R["h"], R["w"], R["d"], R["lid_t"],
    "#1a1a1a", "盖严：挡光防藻，也挡住营养液表面的蒸发（湿度来源之一）。PP 盖用开孔器或烙铁开孔，不会裂。", hole_in="lid", hole="board")
cyl("气石", "根区", CX + 60, CY + 60, Z_RES + 5, 25, 15, "#cccccc",
    "气泡给根供氧，同时带动水循环，水温、养分均匀。", hole_in="lid", hole="Ø6 气管孔")
cyl("水温探头（不锈钢防水 DS18B20）", "根区", CX + 35, CY,   # 2026-12-20 人定：植物正右方，比右后方离气石远约 5cm（大致位置）
    Z_RES + 20, 6, R["h"], "#ffd24d",
    "测根区水温，加热垫闭环控制。不锈钢外壳，食品安全。", hole_in="lid", hole="Ø7 探头孔（按探头实际直径）")
# 两个浮球装在 3D 打印吊架上，外面套防根罩（cad/parts/float_hanger.py 生成真实零件，这里只画外形）
FH = P["float_hanger"]
GX, GY = CX - 62, CY - 30                     # 罩中心；长边沿 y（2026-12-12 5L 桶上大下小，往中间挪，罩底不碰收进来的桶壁）
G_OUT_X, G_OUT_Y = FH["inner_d"] + 2 * FH["wall"], FH["inner_w"] + 2 * FH["wall"]
G_DEPTH = R["h"] + R["lid_t"] - 45            # 罩伸到盖子上表面以下（罩底离箱底 45mm，见 cad/out/float_hanger/info.json）
box("防根罩 + 浮球吊架（3D 打印 PETG 本色）", "安全", GX - G_OUT_X / 2, GY - G_OUT_Y / 2, Z_LID_TOP - G_DEPTH, G_OUT_X, G_OUT_Y, G_DEPTH, "#eeeeee",
    "方管从水箱盖的方孔插下去，翻边压在盖上，2 颗 M3 不锈钢螺丝固定（在水面以上）。壁和底开 2mm 缝：水能进出，根和藻团进不去，浮球不会被缠住。吊架带两个托板，浮球在桌上装好再整个放进罩里；盖板挡光。",
    opacity=0.2, hole_in="lid", hole="方孔 53.4×35.4（罩外形 +0.6）")
# 真实形状：float_hanger.py 为了打印把 STL 上下翻过来导出了，这里翻回去；零件里浮球排在 x 上，箱子里排在 y 上 → 转 90°
parts[-1]["mesh"] = dict(origin=(GX, GY, Z_LID_TOP), pieces=[dict(stl=f"cad/out/float_hanger/{n}.stl", color=c, rot=90, flipz=True)
                                                             for n, c in (("guard", "#eeeeee"), ("ladder", "#d8d8d8"))])
box("低水位浮球（PP，常开款）", "根区", GX - 9, GY + 12 - 9, Z_RES + 60 - 7, 18, 18, 25, "#ffd24d",
    "缺水：报警、停止加热防干烧，提醒补水。常开款：有水闭合、缺水断开（断线也按缺水）。PP，不选黄铜（可能含铅）。")
HIGH_Z = Z_RES + 3 + R["fill_h"] - 15
box("高水位浮球（PP，常闭款，防溢出）", "安全", GX - 9, GY - 12 - 9, HIGH_Z + 8, 18, 18, 25, "#ff4d4d",
    "液面到满水位就断开。干簧触点只能过小电流（0.5A），所以不串泵电源，而是串在泵驱动的信号里：浮球断开，泵就停，程序出错也不会溢出；ESP32 同时读这个信号知道水满了。")
cyl("触摸电极（316 不锈钢丝）", "互动", CX + 30, CY - 30, Z_RES + 10, 3, Z_LID_TOP + 10 - (Z_RES + 10), "#c0c0c0",   # 上端穿过盖子露出 10mm（mount_check 发现原来没碰到盖子）
    "营养液和植物都导电：摸植物时电容变化，ESP32 触摸引脚检测到。用 316 不锈钢，不用铜（铜离子对植物有毒）。", hole_in="lid", hole="Ø2 电极孔")
cyl("手动加水口（水箱盖前方，带盖，备用）", "根区", CX - 60, CY - 80, Z_RES + R["h"], 20, 12, "#88ccee",
    "备用：泵坏了或第一次加液时，开前门从这里倒。", hole_in="lid")
cyl("补水 / 排水管（食品级硅胶，从盖子伸到箱底）", "根区", CX + 85, CY + 85, Z_RES + 5, 8, Z_IN_TOP - Z_RES - 5, "#88ccee",
    "一根管子两用：泵正转时往水箱补水，反转时从箱底把旧液抽干。沿后右角上到顶板穿线孔，再到控制盒。拿出水箱前先拔开快拆接头。管孔开 Ø6 紧配（管外径 6）：薄盖夹住管子，管口高度不会变。", hole_in="lid", hole="Ø6 管孔（紧配）")
box("漏水检测探头板（水箱底托前左窗口里，齿面朝上，桶底盖在上面）", "安全", CX - R["bottom_w"] / 2 - 4, CY - 75 + P["heat_stack"]["pad_shift_back"] - 2 - 40,
    Z_IN_BOTTOM, 54, 40, 1.6, "#ff4d4d",
    "水箱漏水时报警并切断加热。探头板齿面朝上平躺在底板上，桶底盖在上面：亚克力壁和桶壁的凝结水滴不到它，不会误报；"
    "底板上积水 ≥ 1.6mm（板厚）就从左边隧道流进窗口碰到齿 → 报警。针脚那头伸出桶底 4mm，杜邦线从底托左墙下的隧道出去。"
    "比较器小板在番茄巴士里（2026-12-19 人选 B）。板子按常见 54×40 画（照片量约 52×37），待尺子量。")

# ================= 植物 =================
cyl("定植杯 2 寸（正中心）", "植物", CX, CY, Z_LID_TOP - P["net_cup"]["h"], P["net_cup"]["d"], P["net_cup"]["h"], "#555555",
    "正对灯板中心，光照最均匀。", hole_in="lid", hole="按定植杯杯沿下方外径（到货量）")
NH = P["nursery_hole"]
cyl("育苗孔（育苗盆，扦插 / 备用苗）", "植物", CX + 65, CY - 62, Z_LID_TOP - NH["pot_h"], NH["d"], NH["pot_h"], "#777777",
    "放小海绵块：剪下健康侧芽插进去，泡在同一箱营养液里一两周生根；平时放一棵备用苗。", hole_in="lid")
pmax = P["plant"]["max_height"]
cyl("Micro-Tom 成株包络（约 25cm 高）", "植物", CX, CY, Z_LID_TOP, P["plant"]["max_width"], pmax, "#5cb85c",
    "检查空间：最大高度、宽度不能碰到灯和侧壁。", opacity=0.25)
SK = P["plant_stake"]
Z_STAKE_TOP = Z_LID_TOP + SK["above_lid"]
cyl(f"支撑杆（304 不锈钢 Ø{SK['d']}，定植杯正后方）", "植物", CX, CY + SK["offset"], Z_RES + 3, SK["d"], Z_STAKE_TOP - Z_RES - 3, "#c0c0c0",
    "2026-12-12 人定用支撑杆代替吊绳：从水箱盖小孔插到箱底，和水箱、植物一起端出来，不用解绳。番茄不会自己爬：长到约 10cm 起，用软扎带把主茎松松绑在杆上，每隔几厘米一处。",
    hole_in="lid", hole=f"Ø{SK['d'] + 1} 支撑杆孔")
# 2026-12-19 人选 B：打印杆套 + 垫圈夹住薄盖，杆子不再晃（cad/parts/stake_collar.py）
box("杆套 + 垫圈（3D 打印 PETG，夹住水箱盖、扶住支撑杆）", "植物", CX - 14, CY + SK["offset"] - 7, Z_LID_TOP - R["lid_t"] - 2, 28, 28, R["lid_t"] + 2 + 22, "#e8553f",
    "杆套圆盘 Ø28 压在盖子上、套筒 Ø9 高 20 套住杆；垫圈 Ø20 在盖子下面往上顶。两件都紧配 Ø3 杆，把 1.1mm 薄盖夹在中间，杆子歪不了；杆底顶在桶底（套一段硅胶管防滑）。", opacity=0.3)
parts[-1]["mesh"] = dict(origin=(CX, CY + SK["offset"], Z_LID_TOP), pieces=[dict(stl=f"cad/out/stake_collar/{n}.stl", color="#e8553f") for n in ("collar", "washer")])
_MC = P["prints"]["motor_clip"]
_MC_Z = Z_STAKE_TOP - _MC["bore_depth"]
box("马达夹子（3D 打印，套在支撑杆顶上）", "互动", CX - _MC["d"] / 2, CY + SK["offset"] - _MC["d"] / 2, _MC_Z, _MC["d"], _MC["d"], _MC["h"], "#e8553f",
    "cad/parts/motor_clip.py：杆孔 Ø3.15 深 12 套在杆顶（滴一点鱼缸硅胶），顶面浅坑放扁平马达，侧面线槽让马达线顺着杆下来。", opacity=0.3)
parts[-1]["mesh"] = dict(origin=(CX, CY + SK["offset"], _MC_Z), pieces=[dict(stl="cad/out/motor_clip/clip.stl", color="#e8553f")])
cyl("振动马达（扁平 Ø10×2.7，贴在马达夹子顶上）", "互动", CX, CY + SK["offset"], _MC_Z + _MC["h"] - _MC["pocket"], _MC["motor_d"], _MC["motor_t"], "#b36bff",
    "LCM1027 扁平马达背胶贴在夹子顶面；振动顺着杆传到绑在上面的茎：人不在时自动授粉。线沿杆下来，在盖子上方用接头和控制盒的线连。")

# ================= 光、气流、加热、箱内传感器、摄像头 =================
LP = L["plate"]
box("灯板散热铝板 200×200×3mm（4 个吊架挂在顶板下）", "光", CX - LP["w"] / 2, CY - LP["d"] / 2, Z_IN_TOP - LP["air_gap"] - LP["t"], LP["w"], LP["d"], LP["t"],
    "#b0b7bf", "2026-12-12 人定：灯吊在箱子里面，顶板不开灯孔。铝板把灯板的热摊开；铝板上面留 15mm 空隙，热空气顺着空隙流到后右角的排气扇排走。"
    "吊架用木螺丝拧在顶板下面，不穿透顶板。")
# 4 个灯板吊架（cad/parts/lamp_hanger.py 出打印件；这里画外形：翼板 + 竖板 + 托片的外包盒）
HG = LP["hanger"]
HG_SPAN = HG["tab_in"] + HG["gap"] - 1 + HG["web_t"] + HG["flange_out"]       # 垂直于板边的总长（托片伸进铝板 12）
Z_PLATE_TOP = Z_IN_TOP - LP["air_gap"]
PX0, PX1, PY0, PY1 = CX - LP["w"] / 2, CX + LP["w"] / 2, CY - LP["d"] / 2, CY + LP["d"] / 2
HANGERS = {"前": (CX - HG["w"] / 2, PY0 - HG_SPAN + 12, HG["w"], HG_SPAN),
           "后": (CX - HG["w"] / 2, PY1 - 12, HG["w"], HG_SPAN),
           "左": (PX0 - HG_SPAN + 12, CY - HG["w"] / 2, HG_SPAN, HG["w"]),
           "右": (PX1 - 12, CY - HG["w"] / 2, HG_SPAN, HG["w"])}
for side, (hx, hy, hw, hd) in HANGERS.items():
    box(f"灯板吊架·{side}（3D 打印 PETG / ASA）", "光", hx, hy, Z_PLATE_TOP, hw, hd, LP["air_gap"], "#ff9f43",
        "翼板用 2 颗 ST3.5×12 木螺丝从下面拧进顶板（不穿透）；托片压在铝板边上，M3×10 从铝板下面穿上来拧进托片的六角螺母槽。"
        "装法：顶板拆下来翻过来放桌上，先拧 4 个吊架，再把铝板（已装好灯板）放到托片上拧 M3，最后整块顶板装回去。", opacity=0.2)
    # 真实形状：lamp_hanger.py 的 x = 垂直板边往外，0 = 铝板边；按四条边转过去
    _o, _r = {"前": ((CX, PY0), -90), "后": ((CX, PY1), 90), "左": ((PX0, CY), 180), "右": ((PX1, CY), 0)}[side]
    parts[-1]["mesh"] = dict(origin=(*_o, Z_PLATE_TOP), pieces=[dict(stl="cad/out/lamp_hanger/lamp_hanger.stl", color="#ff9f43", rot=_r)])
cyl("LED 植物灯板（拧在铝板下面）", "光", CX, CY, Z_LAMP_BOTTOM, L["w"], L["t"],
    "#fff2a8", "固定高度，苗小时调暗。灯的热量全留在箱里：冬天帮加热，夏天靠排气扇排走（见 sim/out/thermal_report.md）。")
# 2026-12-17 按 PTC 实物（93×31×25，风从 25 厚度穿过）重排，人选 A：暖风盒支架（cad/parts/heater_box.py）贴在后左角，VHB 粘亚克力。
# 从后往前：后板 | 15mm 进风空隙 | 风扇 | 风扇板 | 12mm 过渡风道 | 法兰板 | PTC → 暖风朝前门。支架最低点比水箱盖高 4mm（水箱能端出来）。
PT, HB = HT["ptc"], HT["heater_box"]
_hb_z = Z_LID_TOP + HB["lid_clear"] if HB["position"] == "low" else Z_LID_TOP + P["plant"]["max_height"] + HB["high_above_plant"]
HB_O = (TA, D - TA, _hb_z)                                 # 支架局部原点（贴左壁、贴后板、最低点）
_t = HB["t"]
_fan_cx = _t + PT["fin_center_from_tab_end"]
_y_fan_front = -HB["back_gap"] - 10
_y_ptc = _y_fan_front - _t - HB["duct"] - _t - PT["t"]
_hb_h = HB["zc"] + 20 + _t
box("循环风扇 40mm（后左角暖风盒里，经风道朝前门吹）", "气流", HB_O[0] + _fan_cx - 20, HB_O[1] + _y_fan_front, HB_O[2] + HB["zc"] - 20, 40, 10, 40, "#7fd1b9",
    "常开低速：吹前门内壁防雾、温度均匀、轻摇植株让茎更壮；吹气口的 CO₂ 在它进风侧，马上混匀。"
    "TL-B4010W 40×40×10。后面离后板 15mm，上下敞开进风。")
box("暖风 PTC 恒温发热片（DQ-54B2 12V，93×31×25，风道出口前）", "加热", HB_O[0] + _t, HB_O[1] + _y_ptc, HB_O[2] + HB["zc"] - PT["w"] / 2,
    PT["l"], PT["t"], PT["w"], "#ff7043",
    "冷了就开：风扇吹过 PTC 变成暖风，暖空气、也吹暖前门防雾。PTC 到一定温度会自己限流，比电热丝安全。"
    "固件保证“PTC 开时风扇一定开”；另串温度保险丝。尺寸 2026-12-17 人实测（photo/PTC.jpg）。")
box("风扇 + PTC 支架（暖风盒，3D 打印 ASA，后左角）", "加热", HB_O[0], HB_O[1] + _y_ptc - 3, HB_O[2], _t + PT["l"], 3 - _y_ptc, _hb_h, "#3a3a3a",
    "一个打印件装三样（cad/parts/heater_box.py）：风扇 4 颗 M3 自攻；Ø38 → 63×25 过渡风道；PTC 两个挂耳 M4 + 螺母穿长圆孔。"
    "左板整面、右后立板背面贴黑色 3M VHB，粘在左侧板和后板内侧（不打孔）。ASA / PC。")
parts[-1]["mesh"] = dict(origin=HB_O, pieces=[dict(stl="cad/out/heater_box/heater_box.stl", color="#2e2e2e")])
# 2026-12-17 人定：排气扇挪到后左角（穿线孔留在后右角）。保留顶板 LED 时孔要在板边 7.5–47mm 那一圈里 → 孔中心离两边各 27.5（顶板坐标）
EXH_X, EXH_Y = TOP_OX + 27.5 - 20, TOP_OY + P["box"]["top_d"] - 27.5 - 20
box("排气风扇 40mm（顶板后左角，放在顶板上面，盖住 Ø35 孔）", "气流", EXH_X, EXH_Y, H + P["prints"]["exhaust_hood"]["pad_t"], 40, 40, P["prints"]["exhaust_hood"]["fan_rubber_h"], "#7fd1b9",
    "2026-12-12 从后右角往前挪 60mm，把后右角让给 Ø50 穿线孔：竖线槽上到顶直接拐进孔，顶上不用绕。湿度或 CO₂ 过高、或箱内太热时运行。热湿空气往上走，从顶部排出最顺；正好抽走灯板铝板上面那层热空气。", hole_in="wood_top", hole="Ø35 圆孔（风扇 40×40 盖住孔，用 35mm 开孔器）")
_EH = P["prints"]["exhaust_hood"]
box("排气扇罩（3D 打印，百叶 + 单向挡板，罩住风扇）", "气流", EXH_X - 4, EXH_Y - 4, H, _EH["out"], _EH["out"], _EH["body_h"] + _EH["lid_t"], "#5fb8a0",
    "cad/parts/exhaust_hood.py，四件：主体 + 顶盖 + 挡板 + 风扇垫片。风扇往上吹开挡板，从前、左、右百叶缝出去；风扇停时挡板靠自重落下盖住出风口，箱子就密封。"
    "前、右两片翼板各 1 颗 ST3.5×12 木螺丝拧在顶板上面，风扇夹在罩子台阶和顶板之间。PETG / ASA。", opacity=0.3)
parts[-1]["mesh"] = dict(origin=(EXH_X - 4, EXH_Y - 4, H), pieces=[dict(stl=f"cad/out/exhaust_hood/{n}.stl", color=c) for n, c in
                         (("body", "#e8553f"), ("lid", "#e8553f"), ("flap", "#333333"), ("pad", "#333333"))])
_IC = P["prints"]["intake_cap"]
cyl("进气管管帽（3D 打印，夹过滤棉）", "气流", 25, 25, H, _IC["flange_d"], _IC["above_board"] + 1.5 + _IC["filter_t"] + 2, "#5fb8a0",
    "cad/parts/intake_cap.py，两件：管帽 + 格栅盖。翻边 Ø34 坐在顶板上，进气管上端插进套筒挂住；中间夹一片 Ø25 过滤棉，挡灰挡虫。", opacity=0.3)
parts[-1]["mesh"] = dict(origin=(25, 25, H), pieces=[dict(stl=f"cad/out/intake_cap/{n}.stl", color="#e8553f") for n in ("cap", "grille")])
cyl("进气管（顶板前左开孔，管子伸到箱内下部）", "气流", 25, 25, Z_LID_TOP + 10, 20, Z_IN_TOP - Z_LID_TOP - 10 + TW + P["prints"]["intake_cap"]["above_board"], "#7fd1b9",
    "排气时房间空气从这里进。管口在箱内下部，进来的冷空气先经过风扇和 PTC 被加热，不会直接从顶部短路到排气扇。"
    "2026-12-12：透明亚克力管 Ø20；上端管帽夹过滤棉，不用手动盖——排气扇罩里有单向挡板，风扇停时挡板落下，箱子就密封。灯板铝板前左角也切掉 35×35 让开这根管。", opacity=0.6, hole_in="wood_top")
CHX, CHY = TOP_OX + P["box"]["top_w"] - 27.5, TOP_OY + P["box"]["top_d"] - 27.5    # 穿线孔：后右角，离两边各 27.5（顶板坐标）
cyl(f"穿线孔 Ø{CC['grommet_d']} 通孔（顶板后右角，正对竖线槽，不装孔盖）", "箱体", CHX, CHY, H - TW, CC["grommet_d"], TW, "#555555",
    "所有线（加热垫、PTC、风扇、传感器）和管（气管、吹气管、排水管）从这一个孔进出，沿右后角整齐走下来，藏在植物后面。"
    "2026-12-18 人定：不装穿线孔盖，直接用 Ø35 通孔（竖线槽弯头整个罩住，看不到孔），缝隙用电工密封胶泥堵住。摄像头线不过这个孔（从弯头前面出来去小鸟）。",
    hole_in="wood_top")
_SS = P["prints"]["sensor_shade"]; _SO = _SS["inner"] / 2 + _SS["wall"]
SH_O = (W - 15 - 14, 105, Z_LID_TOP + 200)          # 遮光罩底面中心：线孔（罩子局部 x=+14）正对吊线
box("箱内温湿度 + CO₂ 传感器（吊在顶板下，冠层高度）", "传感器", SH_O[0] - _SO, SH_O[1] - _SO, SH_O[2], 2 * _SO, 2 * _SO, _SS["h"], "#ffd24d",
    "用硬线从顶板吊下来，位于冠层高度、右前方；带孔遮光罩防灯直射；离吹气口和暖风最远，测到的是混合后的空气。"
    "2026-12-17 出顶板图时发现：吊线孔原来在铝板范围里（线会穿过铝板），也挨着右边吊架，挪到铝板右边外面，吊线挂在传感器右侧。"
    "遮光罩 cad/parts/sensor_shade.py：两个模块 VHB 贴在中间立板两面，线从顶面孔进、扎带捆住。", opacity=0.3)
parts[-1]["mesh"] = dict(origin=SH_O, pieces=[dict(stl="cad/out/sensor_shade/shade.stl", color="#f2f2f2")])
cyl("传感器吊线（从顶板到传感器，走铝板和右壁之间）", "传感器", W - 15, 105, SH_O[2] + _SS["h"], 6.3, Z_IN_TOP - SH_O[2] - _SS["h"] + TW, "#ffd24d",
    "铝板右边到右壁有 25mm，吊线在中间。2026-12-18 人实测 4 芯线外径 6.3：顶板原来打的 Ø4 孔要扩到 Ø7。", hole_in="wood_top", hole="Ø7 吊线孔（原 Ø4，要扩孔）")
CAM_Z = H + 33                       # = bird.py 的 PERCH_B
CAM_W, CAM_D, CAM_H = 60, 54, 64     # 小鸟外壳（cad/parts/bird.py，2026-12-12），里面装微雪 ESP32-S3-CAM-OV5640 + 配套方形喇叭
# 小鸟和树枝支架用打印件的真实形状（cad/parts/bird.py 的 STL，压缩后嵌进 3D 预览）。
# 小鸟坐标：原点 = 小鸟底面中心，+y 朝植物（朝箱内），树枝底座在 y 120–154。
BIRD_O = (CX, TOP_OY - 112, H + 33)   # 顶板前沿在小鸟坐标 y = 50 + PERCH_EXT = 112；2026-12-24 直头 Type-C：小鸟抬高 14 → 33、再往前 12


def bird_part(name, group, lo, hi, pieces, color, why):
    """lo / hi：零件在小鸟坐标里的外形范围（来自 STL，2026-12-12 生成）；pieces：[(STL 名, 颜色)]"""
    ox, oy, oz = BIRD_O
    box(name, group, ox + lo[0], oy + lo[1], oz + lo[2], hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], color, why)
    parts[-1]["mesh"] = dict(origin=BIRD_O, pieces=[dict(stl=f"cad/out/bird/{n}.stl", color=c) for n, c in pieces])


bird_part("树枝支架（顶板前沿，3D 打印）", "箱体", (-18, -22, -42), (72, 154, 0.8), [("perch", "#8a5a3b")], "#8a5a3b",
          "底座 2 颗木螺丝拧在顶板上，树枝从小鸟右边绕过来托住它（2026-12-17：加长 50mm、改成 L 形，不挡镜头视线，cad/camera_view.py 逐条视线检查）；不连前门，开门时门从下方转过，摄像头角度不变。Type-C 直头从树桩里竖着插进小鸟，线按进树枝底面的槽走回顶板。")
bird_part("小鸟（微雪 ESP32-S3-CAM-OV5640 + 配套方形喇叭，站在树枝支架前端）", "传感器", (-33.5, -45.2, -3), (33.5, 26.6, 69.9),
          [("bird_back", "#f6c344"), ("bird_front", "#f6c344"), ("beak", "#e8893c"), ("eye_left", "#1a1a1a"),
           ("eye_right", "#1a1a1a"), ("crest", "#3f9a4f")], "#f6c344",
          "自带 ESP32，自己连 Wi-Fi 上传，只拉一根 5V 线。面朝植物、背对人：胸口的摄像头向下约 55° 透过前门拍整株和后板网格，背上的喇叭朝人说话。"
          "打印件见 cad/out/bird/（cad/parts/bird.py）。")


# ================= 检查 =================
def checks() -> list[tuple[str, bool, str]]:
    res = []
    plant_top = Z_LID_TOP + pmax
    gap = Z_LAMP_BOTTOM - plant_top
    res.append(("植株顶到灯的距离", gap >= L["min_clearance"], f"{gap:.0f} mm（要求 ≥ {L['min_clearance']} mm）"))
    inner_w = W - 2 * TA
    side = (inner_w - R["w"]) / 2
    res.append(("水箱放得进展示盒、能从前门拿出", side >= 10, f"水箱两侧各留 {side:.1f} mm（桶口最宽处）"))
    pside = (inner_w - P["plant"]["max_width"]) / 2
    res.append(("植株不碰侧壁", pside >= 10, f"单侧余量 {pside:.0f} mm"))
    # 2026-12-17 门磁座在箱内右前角：水箱要能从前门整个端出来（门磁座在水箱右边以外），门磁座不碰铝板
    _tank = next(p for p in parts if p["name"].startswith("水箱"))
    _seats = [p for p in parts if p["name"].startswith("门磁座")]
    _sg = min(p["x"] for p in _seats) - (_tank["x"] + _tank["w"])
    res.append(("门磁座不挡水箱端出来", _sg >= 2, f"门磁座离水箱右边 {_sg:.0f} mm（≥ 2）"))
    # 2026-12-17：PTC 实物比原来的占位块大，放低了会伸进成株范围（叶子碰到发热片）。暖风盒离植株包络要 ≥ 20mm
    env = next(p for p in parts if p["name"].startswith("Micro-Tom"))
    hb = next(p for p in parts if p["name"].startswith("风扇 + PTC 支架"))
    zover = hb["z"] < env["z"] + env["h"] and hb["z"] + hb["h"] > env["z"]
    nx = min(max(env["cx"], hb["x"]), hb["x"] + hb["w"]); ny = min(max(env["cy"], hb["y"]), hb["y"] + hb["d"])
    hb_gap = ((nx - env["cx"]) ** 2 + (ny - env["cy"]) ** 2) ** 0.5 - env["dia"] / 2 if zover else 999.0
    res.append(("暖风盒不碰植株（叶子离 PTC ≥ 20mm）", hb_gap >= 20,
                f"离成株包络 {hb_gap:.0f} mm" if zover else "暖风盒在植株高度范围以外"))
    liquid_top = Z_RES + 3 + R["fill_h"]
    cup_bottom = Z_LID_TOP - P["net_cup"]["h"]
    res.append(("液面位置合适（杯底最多浸入 20mm）", liquid_top <= cup_bottom + 20,
                f"液面 {liquid_top:.0f} mm，杯底 {cup_bottom:.0f} mm"))
    # 上大下小：内边长从桶底（底外边长 − 6）线性变到桶口内边长（外边长 − 18，人给 208 → 190）
    a0, a1, depth = R.get("bottom_w", R["w"]) - 6, R["w"] - 18, R["h"] - 3
    a_mid = a0 + (a1 - a0) * (R["fill_h"] / 2) / depth
    vol = a_mid * a_mid * R["fill_h"] / 1e6
    res.append(("营养液 3–5 L（桌边水桶每天自动补水）", 3.0 <= vol <= 5.5, f"约 {vol:.1f} L（按截面估，到货加水实测）"))
    # 防根罩伸到盖子下面：罩底那一高度的桶壁内边（线性收窄）离罩外壁 ≥ 3mm
    g_depth = G_DEPTH - R["lid_t"]
    half_wall = a1 / 2 - (a1 - a0) / 2 * min(g_depth / depth, 1)
    g_clear = min(half_wall - abs(GX - CX) - G_OUT_X / 2, half_wall - abs(GY - CY) - G_OUT_Y / 2)
    res.append(("防根罩不碰上大下小的桶壁", g_clear >= 3, f"罩底处离桶壁 {g_clear:.0f} mm（要求 ≥ 3 mm）"))
    import math
    area = sum(math.pi * it[1] ** 2 / 4 for it in CC["items"])
    fill = area / (CC["inner_x"] * CC["inner_y"])
    res.append(("竖线槽装得下所有线和管", fill <= CC["fill_max"], f"{len(CC['items'])} 根，约 {area:.0f} mm²，占槽内 {CC['inner_x']}×{CC['inner_y']} 的 {fill:.0%}（≤ {CC['fill_max']:.0%}）"))
    head = next(p for p in parts if p["name"].startswith("蠕动泵泵头"))
    tr_x1 = W + CC_X + P["prints"]["cable_trough"]["cover_t"]
    res.append(("车外泵头不碰竖线槽", head["x"] - tr_x1 >= 2, f"泵壳左边离线槽盖板 {head['x'] - tr_x1:.1f} mm（要求 ≥ 2；管口另外插进盖板缺口）"))
    ports = next(p for p in parts if p["name"].startswith("蠕动泵管口"))
    _ph = P["control_box"]["paw_h"]
    _n0, _n1 = 34 - 12.6 - 5 + _ph, 34 + 12.6 + 5 + _ph                     # 和 cad/parts/cable_trough.py 的 PUMP_NOTCH 一致
    _pz0, _pz1 = ports["z"], ports["z"] + ports["h"]
    res.append(("蠕动泵管口对准竖线槽盖板缺口", _n0 <= _pz0 and _pz1 <= _n1, f"管口 z {_pz0:.0f}–{_pz1:.0f}，缺口 z {_n0:.0f}–{_n1:.0f}"))
    # 2026-12-18 加：车尾线缆出口（28×46，R8 圆角）和竖线槽窗口（x 4–34）对上的那块要装得下除营养液管以外的全部线和管（营养液管从车外泵头直接进槽）
    _ex = [it for it in CC["items"] if "营养液" not in it[0]]
    _ea = sum(math.pi * it[1] ** 2 / 4 for it in _ex)
    _ov = (min(12 + 28, 34) - max(12, 4)) * 46 - (4 - math.pi) * 8 * 8 / 2
    res.append(("车尾线缆出口装得下", _ea / _ov <= 0.5, f"{len(_ex)} 根约 {_ea:.0f} mm²，出口和线槽窗口对上 {_ov:.0f} mm²，占 {_ea / _ov:.0%}（≤ 50%）"))
    thru = [it for it in CC["items"] if "top" not in it[2:]]
    garea = sum(math.pi * it[1] ** 2 / 4 for it in thru)
    gfill = garea / (math.pi * CC["grommet_inner"] ** 2 / 4)
    res.append(("顶板穿线孔过得去", gfill <= 0.5, f"Ø{CC['grommet_inner']} 通孔（不装孔盖）过 {len(thru)} 根，占 {gfill:.0%}（≤ 50%，缝隙用胶泥堵）"))
    gx, gy, gr = CHX, CHY, CC["grommet_d"] / 2
    edge = min(TOP_OX + P["box"]["top_w"] - gx - gr, TOP_OY + P["box"]["top_d"] - gy - gr)
    fan_gap = ((gx - EXH_X - 20) ** 2 + (gy - EXH_Y - 20) ** 2) ** 0.5 - gr - 35 / 2
    # 顶板下面：传感器吊线、穿线孔不压铝板，吊架不挨吊线（2026-12-17 出顶板图时加）
    wire = next(p for p in parts if p["name"].startswith("传感器吊线"))
    wire_gap = min(wire["cx"] - PX1, (W - TA) - wire["cx"])
    hr = HANGERS["右"]
    wire_hg = min(abs(wire["cy"] - hr[1]), abs(wire["cy"] - (hr[1] + hr[3])))
    chB = LP["chamfer_back_right"]
    hole_plate = ((gx + gy) - (PX1 + PY1 - chB)) / 2 ** 0.5 - gr        # 穿线孔边到铝板后右斜边
    ex, ey, er = EXH_X + 20, EXH_Y + 20, 35 / 2                          # 排气扇 Ø35 孔
    def circle_box(cx, cy, r, b):
        nx, ny = min(max(cx, b[0]), b[0] + b[2]), min(max(cy, b[1]), b[1] + b[3])
        return ((cx - nx) ** 2 + (cy - ny) ** 2) ** 0.5 - r
    exh_hg = min(circle_box(ex, ey, er, b) for b in HANGERS.values())
    res.append(("顶板下面不打架（吊线、穿线孔、排气孔、吊架、铝板）", wire_gap >= 8 and wire_hg >= 5 and hole_plate >= 0 and exh_hg >= 2,
                f"吊线离铝板 / 右壁 {wire_gap:.1f} mm（≥ 8），离右吊架 {wire_hg:.1f} mm（≥ 5）；穿线孔离铝板斜边 {hole_plate:.1f} mm（≥ 0）；"
                f"排气孔离最近的吊架 {exh_hg:.1f} mm（≥ 2）"))
    # 保留顶板自带 LED 胶带时：每个孔都要在 LED 外边以外、亚克力内面以内（板边 7.5–47mm 那一圈）
    led = P["box"].get("top_led_from_edge")
    if led:
        x0, y0 = TOP_OX, TOP_OY
        x1, y1 = x0 + P["box"]["top_w"], y0 + P["box"]["top_d"]
        bad = []
        for p in parts:
            if p.get("hole_in") != "wood_top" or p.get("hole") == "board":
                continue
            if p["shape"] == "cyl":
                cx, cy = p["cx"], p["cy"]
                r = p["dia"] / 2
            else:
                cx, cy, r = p["x"] + p["w"] / 2, p["y"] + p["d"] / 2, 35 / 2
            wall = min(cx - r - x0, x1 - cx - r, cy - r - y0, y1 - cy - r)
            inside_led = (x0 + led - 1 < cx + r and cx - r < x1 - led + 1) and (y0 + led - 1 < cy + r and cy - r < y1 - led + 1)
            if wall < 7.5 + 1 or inside_led:
                bad.append(p["name"].split("（")[0])
        res.append(("顶板开孔不碰自带 LED 胶带和亚克力壁", not bad,
                    f"孔都在板边 8.5–{led - 1}mm 那一圈里" if not bad else "碰到：" + "、".join(bad)))
    res.append(("穿线孔离板边、排气扇够远", edge >= 10 and fan_gap >= 5, f"离板边 {edge:.0f} mm（≥ 10），离排气扇 {fan_gap:.0f} mm（≥ 5）"))
    # KSD301 / 保险丝在水箱后面露出的那条加热垫上：不能被上大下小的桶壁压到
    tank_half_at = (R.get("bottom_w", R["w"])) / 2 + (R["w"] - R.get("bottom_w", R["w"])) / 2 * 12 / (R["h"] + R["lid_t"])
    ksd_gap = (PAD_Y + 150 - 20) - (CY + tank_half_at)
    pad_back = (D - TA) - (PAD_Y + 150)
    res.append(("KSD301 和保险丝不被水箱压住", ksd_gap >= 1 and pad_back >= 5, f"离桶壁 {ksd_gap:.1f} mm（≥ 1），加热垫离后壁 {pad_back:.0f} mm（≥ 5）"))
    stake_gap = Z_LAMP_BOTTOM - Z_STAKE_TOP
    res.append(("支撑杆顶到灯的距离", stake_gap >= 100, f"{stake_gap:.0f} mm（要求 ≥ 100 mm）"))
    margin = (CB["w"] - SCR_W) / 2
    res.append(("屏幕放得进控制盒正面", margin >= 5 and SCR_Z >= 55,
                f"屏幕两侧各留 {margin:.1f} mm；屏幕底边离车底 {SCR_Z:.0f} mm（≥ 55：下面是三个按键和格栅，见 cad/parts/bus.py）"))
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


def add_sight() -> None:
    """3D 预览里画小鸟的镜头和视线（2026-12-17 人问“摄像头在哪、怎么对准”）：
    黑点 = 镜头（小鸟胸口，cad/parts/bird.py cam_frame()）；黑线 = 镜头朝向；绿色扇面 = 拍整株要的视线范围
    （上边 = 看到植株最远最高点，下边 = 看到最近最低点；和 cad/camera_view.py 同一套算法）。视场角待查，不画视场。"""
    import math
    import re
    tilt = float(re.search(r"^CAM_TILT = ([\d.]+)", (HERE / "parts/bird.py").read_text(encoding="utf-8"), re.M).group(1))
    bird = next(p for p in parts if p["name"].startswith("小鸟"))
    pick = lambda k: next(p for p in parts if p["name"].startswith(k))
    lens = (0.0, 20.8, 20.0)                       # 小鸟坐标
    o = bird["mesh"]["origin"]
    ly, lz = o[1] + lens[1], o[2] + lens[2]
    cup, lamp, lid = pick("定植杯"), pick("LED 植物灯板"), pick("水箱盖")
    top_z = lamp["z"] - 140
    ang = lambda y, z: math.degrees(math.atan2(lz - z, y - ly))
    bird["mesh"]["sight"] = dict(lens=lens, tilt=tilt, lo=round(ang(cup["cy"] + 80, top_z), 1),
                                 hi=round(ang(cup["cy"] - 80, lid["z"]), 1), reach=round(260 - ly, 1))


def main() -> int:
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    results = checks()
    add_sight()
    try:                                    # 固定方式（cad/mounts.yaml）：写进每个零件，3D 预览里没定的画红框
        import mount_check
        for i, mt in mount_check.match(parts).items():
            if mt.get("method") not in ("self", "none"):
                parts[i]["mount"] = {k: mt.get(k) for k in ("method", "to", "how", "status", "todo")}
    except ImportError:
        pass
    data = {"params": P, "parts": parts, "checks": [dict(name=n, ok=o, detail=d) for n, o, d in results]}
    try:
        import assembly                     # 第 6 步：分步装配数据（需要 pyyaml）
        data["assembly"] = assembly.viewer_data(parts)
    except ImportError:
        data["assembly"] = []
    (out / "layout.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    template = (HERE / "viewer_template.html").read_text(encoding="utf-8")
    # 打印件的真实形状只放进网页（layout.json 保持小）；STL 不在（没生成过）就还是画方块
    import mesh_lite
    meshes = {}
    for p in parts:
        for pc in p.get("mesh", {}).get("pieces", []):
            f = HERE.parent / pc["stl"]
            key = pc["stl"] + (f"@{pc.get('rot', 0)}{'F' if pc.get('flipz') else ''}" if pc.get("rot") or pc.get("flipz") else "")
            pc["key"] = key
            if f.exists() and key not in meshes:
                meshes[key] = mesh_lite.pack(f, 1.0, pc.get("rot", 0), pc.get("flipz", False))
    data_html = dict(data, meshes=meshes)
    (out / "layout.html").write_text(template.replace("/*__LAYOUT__*/null", json.dumps(data_html, ensure_ascii=False)),
                                     encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"零件 {len(parts)} 个")
    for n, o, d in results:
        print(f"  {'✅' if o else '❌'} {n}: {d}")
    print(f"已生成 {out / 'layout.html'}")
    return 0 if all(o for _, o, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
