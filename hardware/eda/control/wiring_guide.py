"""接线助手：和焊接助手一样的网页，按 docs/build/bench-test.md 的测试顺序，一个一个插座告诉你：
板子上哪个插座（放大、每个焊盘写网络、黄圈 = 1 脚）、用什么线、每根线接到设备的哪个脚、接头在哪、怎么测。

为什么要它（2026-12-22 人）：“把所有的接口都用 IE 那种形式给我看”。
数据来源：
  焊盘位置 / 网络：hardware/eda/control/results/aiplant-control-gerber.zip（下单那份）的飞针文件，和焊接助手同一份
  插座脚的网络：hardware/circuit/netlist.json（程序生成的原理图网表）——两份对不上就报错，不出网页
  设备那头的脚、线材、长度：本文件 STEPS（照 docs/build/bench-test.md、hardware/bom.yaml、docs/wiring.md 写）
运行：.venv/Scripts/python.exe -X utf8 hardware/eda/control/wiring_guide.py → docs/build/wiring-guide.html
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from solder_guide import board_bg, components, load  # noqa: E402

OUT = ROOT / "docs/build/wiring-guide.html"
NETLIST = ROOT / "hardware/circuit/netlist.json"
REVERSED = {"J3", "J4", "J7", "J8", "J9", "J10", "J15", "J17", "J18", "J22"}   # 4P XH 插座焊转了 180°（2026-12-20 人发现）

# 护套线颜色约定（bench-test.md 0.1）：红 = 电源，黑 = 地，另外两根人自己记
RED, BLK, C3, C4 = "#e53935", "#222222", "#f2c200", "#43a047"
POWER = {"3V3", "5V", "12V", "LEAK_VCC"}


def link(j, dev, where, cable, pins, sheath=None, note=""):
    """一个插座 → 一个设备。pins = {板子脚号: (设备脚名, 设备自带线颜色或 None)}；sheath = (护套线, 估计长度)"""
    return dict(j=j, dev=dev, where=where, cable=cable, pins={k: list(v) if isinstance(v, tuple) else [v, None] for k, v in pins.items()},
                sheath=list(sheath) if sheath else None, note=note)


S4 = "4 芯护套线 RVV 4×0.2"
S2 = "2 芯护套线 RVV 2×0.75"
STEPS = [
    dict(id="1", phase="第一阶段：只插 USB", title="漏水检测",
         links=[link("J13", "漏水比较器小板（LM393）", "巴士里", "XH 3P 端子线", {"1": "VCC", "2": "GND", "3": "DO"},
                     note="AO 脚不接。小板另一头 2 根针 → 4 芯护套线用 2 根（不分正负）→ 箱底探头板，估计 1.75 m。")],
         test="探头干着：漏水 = 0；湿手指按住探头的齿：漏水 = 1。小板灯每 2 秒闪一下是正常的（只在读数时通电）。",
         feedback="干、湿各是多少；反了要改固件 LEAK_ACTIVE_LOW。"),
    dict(id="2", phase="第一阶段：只插 USB", title="箱内温湿度 AHT30",
         links=[link("J7", "AHT30 模块（箱内）", "箱内，顶板下吊着，冠层高度", "XH 4P 端子线",
                     {"1": "VIN", "2": "GND", "3": "SCL", "4": "SDA"}, (S4, "1.15 m"), "线从顶板 Ø7 吊线孔下去，不走 Ø35 穿线孔。")],
         test="读到箱内温度（约室温）和湿度（30–70%）；对着哈气湿度升。", feedback="R 那一行“箱内”后面的数。"),
    dict(id="3", phase="第一阶段：只插 USB", title="箱外温湿度 + TVOC",
         links=[link("J8", "AHT30 模块（箱外）", "巴士车头格栅右边小隔间", "XH 4P 端子线", {"1": "VIN", "2": "GND", "3": "SCL", "4": "SDA"}),
                link("J9", "GY-SGP41 模块（TVOC）", "巴士车头格栅右边小隔间", "XH 4P 端子线", {"1": "VIN", "2": "GND", "3": "SCL", "4": "SDA"})],
         test="“箱外”有温湿度；“VOC”有数、不带 ×（SGP41 上电约 10 秒预热）。", feedback="R 那一行。"),
    dict(id="4", phase="第一阶段：只插 USB", title="水温 DS18B20",
         links=[link("J11", "DS18B20 防水探头", "水箱里，植物右边", "XH 3P 端子线",
                     {"1": ("红线", "#e53935"), "2": ("黑线", "#222222"), "3": ("黄线", "#f2c200")}, (S4 + "（用 3 根）", "1.4 m"),
                     "探头自带的线和护套线对接，接头在水面以上。护套线第 4 根剪短包好。")],
         test="空气里约室温；握在手里升到约 30°C。", feedback="R 那一行“水”后面的数。"),
    dict(id="5", phase="第一阶段：只插 USB", title="低水位浮球",
         links=[link("J12", "低水位浮球（常开款）", "水箱里，防根罩吊架上", "XH 2P 端子线",
                     {"1": "浮球线 A", "2": "浮球线 B"}, (S4 + "（用 2 根）", "1.55 m"), "浮球两根线不分正负；接头在水面以上。")],
         test="浮球朝下（缺水）：缺水 = 1；用手推上去（有水）：缺水 = 0。", feedback="两种情况各是多少；反了就把两个浮球对调。"),
    dict(id="6", phase="第一阶段：只插 USB", title="触摸电极",
         links=[link("J14", "316 不锈钢丝", "水箱盖上露出 10mm", "XH 2P 端子线（只用 1 脚那根）",
                     {"1": "不锈钢丝（压线端子连接）", "2": "（端子线这根剪短包好）"}, (S4 + "（用 1 根）", "1.45 m"),
                     "不锈钢不好上锡：用压线端子或小螺丝端子把钢丝和导线压在一起，外面套热缩管。")],
         test="不摸、摸着各读一次，“触摸”数值明显变，括号里变 1。", feedback="不摸 / 摸的数值。"),
    dict(id="7", phase="第一阶段：只插 USB", title="三个按键",
         links=[link("J15", "三个按键", "巴士上", "XH 4P 端子线",
                     {"1": "翻页键一只脚", "2": "静音键一只脚", "3": "说话键一只脚", "4": "三个键的另一只脚（连在一起）"},
                     note="三个键的另一只脚用一小段线串起来，再接 4 脚（地）。按下 = 接地。")],
         test="按哪个键，“键”后面三位里对应那一位变一次。", feedback="按每个键时那三位数字。"),
    dict(id="8", phase="第一阶段：只插 USB", title="屏幕",
         links=[link("J3", "2.4 寸屏 ST7789（排针 1–4）", "巴士车头", "XH 4P 端子线", {"1": "GND", "2": "VCC", "3": "SCL", "4": "SDA"}),
                link("J4", "2.4 寸屏 ST7789（排针 5–8）", "巴士车头", "XH 4P 端子线", {"1": "RST", "2": "DC（屏幕背面印 A0）", "3": "BL（这一台对调了）", "4": "CS（这一台对调了）"},
                     note="这一台焊的时候 CS 和 BL 对调了，固件已经跟着改，**不要再改线**。")],
         test="能看到番茄车的脸。整面白：拔 USB 等 10 秒再插。", feedback="2026-12-23 已通过。"),
    dict(id="V", nosolder=True, phase="第二阶段：接 12V（先装 1A 保险丝）", title="量电压：USB 和 12V 能不能同时接（最先做）",
         links=[link("J2", "万用表（直流 20V 档）", "现在是空的 2 脚小插座", "不焊线，只用表笔碰",
                     {"1": ("一根表笔", "#e53935"), "2": ("另一根表笔", "#1e88e5")}, note="两根表笔接反没关系，只是多个负号。金属头不要互相碰到。J2 的 5V 和 CO₂ 插座 J10 的 1 脚是同一个。")],
         test="**只插 USB，不接 12V**，量 J2 的两个脚：**接近 0 V** = 两路 5V 隔开了，可以继续；**有 4–5 V** = 没隔开，不要接 12V。", feedback="量到多少伏。"),
    dict(id="J1", phase="第二阶段：接 12V（先装 1A 保险丝）", title="12V 电源输入（先做这个）",
         links=[link("J1", "12V 电源（调试用适配器 / 实验电源）", "巴士里", "电源线（正式用 1.5mm²）",
                     {"1": "+12V（经保险丝座，先装 1A）", "2": "−（地）"}, note="保险丝座串在正极线上，在板子外面。线头压管型端子再拧进螺丝端子。正负先用万用表确认。")],
         test="接上 12V 不冒烟、不发烫；5V 测点约 5.0V。手放在电源开关上，不对马上断。", feedback="5V 量到多少。"),
    dict(id="9", phase="第二阶段：接 12V（先装 1A 保险丝）", title="CO₂ MH-Z19C",
         links=[link("J10", "MH-Z19C", "箱内，和箱内温湿度同一个罩子", "XH 4P 端子线",
                     {"1": "Vin", "2": "GND", "3": "RX", "4": "TX"}, (S4, "1.15 m"), "用 5V，要等 12V 接上、板上降压出 5V。线走顶板 Ø7 吊线孔。")],
         test="开机约 2.5 分钟后有数，室内约 400–1000；对着呼气会升。", feedback="R 那一行“CO2”。"),
    dict(id="10", phase="第二阶段：接 12V（先装 1A 保险丝）", title="蜂鸣器 + 振动马达",
         links=[link("J21", "蜂鸣器模块 MH-FMG（三针）", "巴士车头格栅左边", "XH 2P 端子线",
                     {"1": "VCC（I/O 也连到这里）", "2": "GND"}, note="模块那头用一小段线把 I/O 和 VCC 连起来：板上开关导通时模块得电、I/O 为高 → 响。"),
                link("J20", "振动马达 1027", "箱内，马达夹子顶上", "XH 2P 端子线",
                     {"1": ("马达红线", "#e53935"), "2": ("马达另一根", "#1e88e5")}, (S4 + "（用 2 根）", "1.25 m"),
                     "马达的线很细：接头加热缩管，再点一点热熔胶，防扯断。")],
         test="等“输出测试”命令加好后，从板子上开一下：响、振。之前先把模块 / 马达直接接 5V 看好不好。", feedback="响没响、振没振。"),
    dict(id="11", phase="第二阶段：接 12V（先装 1A 保险丝）", title="两个风扇",
         links=[link("J17", "循环风扇 TL-B4010W（暖风盒里）", "箱内后左上角", "XH 4P 端子线",
                     {"1": ("插头 1（地）", "#222222"), "2": ("插头 2（12V）", "#f2c200"), "3": ("插头 3（转速）", "#43a047"), "4": ("插头 4（调速）", "#1e88e5")},
                     (S4, "1.15 m"), "剪风扇附带的 30cm 延长线（母头插风扇），不剪风扇本身的线。风扇的 4 根线全是白色，按插头位置认脚；图上的颜色只为区分。"),
                link("J18", "排气风扇 TL-B4010W（顶板上面）", "顶板后左角上面", "XH 4P 端子线",
                     {"1": ("插头 1（地）", "#222222"), "2": ("插头 2（12V）", "#f2c200"), "3": ("插头 3（转速）", "#43a047"), "4": ("插头 4（调速）", "#1e88e5")},
                     (S4, "1.05 m"), "线沿顶板上面走，不进箱子。")],
         test="状态里“循环”有转速（rpm），“排气转”= 1。", feedback="s 那一行。"),
    dict(id="12", phase="第二阶段：接 12V（先装 1A 保险丝）", title="气泵",
         links=[link("J19", "气泵", "巴士里前下", S2 + "（巴士里，很短）", {"1": "气泵 +", "2": "气泵 −"},
                     note="线头压管型端子。气泵线没标正负的话，先直接接 12V 试出正确方向。")],
         test="等“输出测试”命令加好后开一下，气石冒泡。", feedback="冒没冒泡。"),
    dict(id="13", phase="第二阶段：接 12V（先装 1A 保险丝）", title="蠕动泵 + 方向开关 + 高水位浮球",
         links=[link("J23", "方向开关第 1、2 组（换向）→ 蠕动泵", "巴士里", S2 + "（巴士里，很短）",
                     {"1": "开关：第 1 组补水边 + 第 2 组排水边", "2": "开关：第 1 组排水边 + 第 2 组补水边"},
                     note="第 1 组公共脚 → 泵 +，第 2 组公共脚 → 泵 −。拨档就换向。"),
                link("J22", "方向开关第 3、4 组 + 高水位浮球", "巴士里（浮球在水箱里）", "XH 4P 端子线",
                     {"1": "开关第 3 组公共脚", "2": "第 3 组：补水边经高水位浮球 / 排水边直接", "3": "开关第 4 组公共脚", "4": "开关第 4 组补水边（地）"},
                     ("高水位浮球：" + S4 + "（用 2 根）", "1.55 m"), "高水位浮球是常闭款：没满时通，满了断 → 泵一定停（不经过程序）。第 4 组排水边不接。")],
         special="switch",
         test="拨“补水”：补水档 = 1；拨“排水”：= 0。泵的方向等“输出测试”命令好了再测。**这一步做之前叫我，对着开关实物一起认脚。**",
         feedback="两个档位“补水档”的读数。"),
    dict(id="14", phase="第三阶段：大负载（保险丝按实际电流换）", title="LED 灯板",
         links=[link("J16", "LED 灯板（约 24W，2A）", "箱内顶上，铝板下", "螺丝端子 + 管型端子", {"1": "灯板 +", "2": "灯板 −"}, (S2, "1.05 m"))],
         test="安全检查表 A、B 都过了再接。", feedback="亮不亮、电流多少。"),
    dict(id="15", phase="第三阶段：大负载（保险丝按实际电流换）", title="加热垫",
         links=[link("J25", "加热垫（约 30W，2.5A）", "箱底", "螺丝端子 + 管型端子",
                     {"1": "加热垫 +（经 KSD301 40°C + 温度保险丝）", "2": "加热垫 −"}, (S2, "1.55 m"),
                     "KSD301 温控开关和温度保险丝串在 12V 那根线上，贴在加热垫后边露出的那条上。")],
         test="同上。", feedback="电流多少、温控开关有没有到 40°C 断开。"),
    dict(id="16", phase="第三阶段：大负载（保险丝按实际电流换）", title="暖风 PTC",
         links=[link("J24", "暖风 PTC（约 50W，4.2A）", "箱内后左上角暖风盒", "螺丝端子 + 管型端子", {"1": "PTC +", "2": "PTC −"}, (S2, "1.15 m"))],
         test="同上；主保险丝 8A 还是 T10A，到这一步按实测总电流定。", feedback="电流多少。"),
    dict(id="17", phase="第四阶段：小鸟", title="摄像头（小鸟）5V",
         links=[link("J2", "微雪 ESP32-S3-CAM（Type-C 公头电源线）", "顶板上面的小鸟", "XH 2P 端子线 + Type-C 公头线",
                     {"1": ("红（5V）", "#e53935"), "2": ("黑（地）", "#222222")}, note="Type-C 线到货先用万用表认清红 = 5V、黑 = 地。只走竖线槽，从弯头前面 Ø7 小口出来。")],
         test="小鸟串口显示摄像头初始化好了。", feedback="小鸟串口输出。"),
]


def main() -> None:
    fp, g = load()
    comps = components(fp)
    net = {c["ref"]: c for c in json.loads(NETLIST.read_text(encoding="utf-8"))["components"]}
    conns = {}
    seen = []
    for st in STEPS:
        for lk in st["links"]:
            j = lk["j"]; seen.append(j)
            pads = comps[j]["pins"]
            nl = dict(net[j]["pins"])
            for pd in pads:
                nl.setdefault(pd["n"], "不接")                 # 网表里没有的脚 = 板上不连
            for p in pads:                                    # 下单的板子 vs 网表：每个焊盘网络一样
                want = nl.get(p["n"])
                if want and p["net"] != want and not p["net"].startswith("NET_"):
                    sys.exit(f"❌ {j}.{p['n']}：板子 {p['net']} / 网表 {want}")
            if set(lk["pins"]) - set(nl):
                sys.exit(f"❌ {j}：接线写了不存在的脚 {set(lk['pins']) - set(nl)}")
            xs = [p["x"] for p in pads]; ys = [p["y"] for p in pads]
            pad = max(max(p["w"], p["h"]) for p in pads) / 2 + 0.8
            conns[j] = dict(nets=nl, role=net[j]["role"], value=net[j]["value"], rev=j in REVERSED,
                            bb=[min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad], pins=pads)
            for k in lk["pins"]:
                n_ = nl[k]
                lk["pins"][k].append(n_)
                lk["pins"][k].append(RED if n_ in POWER else BLK if n_ == "GND" else "#666666" if n_ == "不接" else None)
    allj = sorted((r for r in net if r.startswith("J") and r not in ("J5", "J6")), key=lambda r: int(r[1:]))
    missing = [j for j in allj if j not in seen]
    if missing:
        sys.exit(f"❌ 接线助手漏了插座：{missing}")
    for st in STEPS:                                          # 护套线：电源红、地黑，信号按出现顺序第 3 / 第 4 色
        for lk in st["links"]:
            k_sig = 0
            for k in sorted(lk["pins"], key=int):
                if lk["pins"][k][3] is None:
                    lk["pins"][k][3] = [C3, C4, C3, C4][k_sig]; k_sig += 1
    data = dict(steps=STEPS, conns=conns)
    html = TEMPLATE.replace("/*DATA*/", json.dumps(data, ensure_ascii=False)).replace("<!--BG-->", "\n".join(board_bg(g, comps)))
    OUT.write_text(html, encoding="utf-8")
    print(f"✅ {OUT.relative_to(ROOT)}：{len(STEPS)} 步、{len(seen)} 个插座（J1–J25 除排母全覆盖），焊盘网络和网表一致")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8"><title>控制板接线助手</title>
<style>
body{margin:0;font-family:"Microsoft YaHei",sans-serif;display:flex;height:100vh;background:#111;color:#eee}
#side{width:330px;overflow:auto;padding:12px;box-sizing:border-box;background:#1b1b1b;flex:none}
#main{flex:1;display:flex;flex-direction:column;min-width:0;overflow:auto}
.ph{font-size:13px;color:#9fd39f;margin:14px 0 4px;font-weight:bold}
.s{display:flex;align-items:center;gap:6px;padding:4px 6px;cursor:pointer;font-size:14.5px;border-radius:4px}
.s:hover{background:#333}.s.sel{background:#5a4a10}.s.done span{color:#6c6;text-decoration:line-through}
.s small{color:#999}
.tip{font-size:12.5px;color:#bbb;background:#262626;padding:8px;border-radius:6px;line-height:1.5}
button{background:#333;color:#eee;border:1px solid #555;padding:4px 10px;border-radius:4px;cursor:pointer}
#head{padding:10px 16px;background:#222;font-size:15px;line-height:1.6}
#head h1{font-size:22px;margin:0 0 4px;color:#ffd24d}
.lk{display:flex;gap:12px;padding:10px 16px;border-top:1px solid #333;flex-wrap:wrap}
.mini{width:430px;height:292px;background:#0b2a17;flex:none;border-radius:6px}
.brd{width:420px;height:300px;background:#0b2a17;flex:none;border-radius:6px}
.dia{flex:1;min-width:520px;max-width:1100px}
.note{font-size:13.5px;color:#ddd;margin:4px 0}
.rev{display:inline-block;background:#b71c1c;color:#fff;padding:1px 8px;border-radius:4px;font-size:13px;margin-left:6px}
.ok{display:inline-block;background:#2e7d32;color:#fff;padding:1px 8px;border-radius:4px;font-size:13px;margin-left:6px}
.box{background:#262626;border-radius:6px;padding:8px 12px;margin:8px 16px;font-size:14px;line-height:1.6}
.box b{color:#ffd24d}
table.sw{border-collapse:collapse;margin:6px 0;font-size:13.5px}table.sw td,table.sw th{border:1px solid #555;padding:4px 8px}
</style></head><body>
<div id="side">
 <div style="font-size:18px;font-weight:bold">控制板接线助手</div>
 <div class="tip">按 <b>docs/build/bench-test.md</b> 的顺序，一步接一样、测一样。点一步：右边是整板图（<b style="color:#ff5252">红框</b> = 这个插座在哪）、插座放大图（<b style="color:#ffd24d">黄圈</b> = 1 脚，每个焊盘写着网络名）和接线图。<br>
 <b style="color:#ff8a65">红色“焊反”</b> = 那 10 个转了 180° 的 4P 插座：插头胶壳反着插，<b>按焊盘名认线，不按线色、不按胶壳上的数字</b>。<br>
 规矩：<b>离方块焊盘（1 脚）最近的那根线就是 1 脚</b>。焊之前先插上，万用表量一遍。<br>
 每做完一步打勾（会记住）。键盘 ← → 换步。</div>
 <div id="list"></div>
 <button onclick="if(confirm('清掉所有勾？'))localStorage.removeItem(KEY),render()">清掉所有勾</button>
</div>
<div id="main"><div id="head">先在左边点第 1 步。</div><div id="body"></div></div>
<svg width="0" height="0" style="position:absolute"><defs><g id="bg"><!--BG--></g></defs></svg>
<script>
const D=/*DATA*/;
const KEY='aiplant-wiring-done';
const done=()=>JSON.parse(localStorage.getItem(KEY)||'{}');
let cur=null;
const NS='http://www.w3.org/2000/svg';
function el(t,a,p){const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);p&&p.appendChild(e);return e}
const md=s=>(s||'').replace(/\*\*(.+?)\*\*/g,'<b style="color:#ff8a65">$1</b>');
function render(){
  const dn=done(),L=document.getElementById('list');L.innerHTML='';let ph=null;
  for(const s of D.steps){
    if(s.phase!==ph){ph=s.phase;const h=document.createElement('div');h.className='ph';h.textContent=ph;L.appendChild(h)}
    const q=document.createElement('div');q.className='s'+(dn[s.id]?' done':'')+(cur===s.id?' sel':'');
    q.innerHTML=`<input type="checkbox" ${dn[s.id]?'checked':''}><span><b>${/^\d/.test(s.id)?'第 '+s.id+' 步':'先做'}</b> ${s.title}</span><small>${s.links.map(l=>l.j).join(' ')}</small>`;
    q.querySelector('input').onclick=e=>{e.stopPropagation();const d=done();d[s.id]=!d[s.id];localStorage.setItem(KEY,JSON.stringify(d));render()};
    q.onclick=()=>{cur=s.id;render();show()};L.appendChild(q)}}
function board(svg,j){
  const c=D.conns[j],[x0,y0,x1,y1]=c.bb,cx=(x0+x1)/2,cy=(y0+y1)/2,w=Math.max(x1-x0,y1-y0)*2.6+10,h=w*0.7;
  el('use',{href:'#bg'},svg);
  el('rect',{x:x0,y:-y1,width:x1-x0,height:y1-y0,fill:'rgba(255,210,77,.15)',stroke:'#ffd24d','stroke-width':.4,rx:.5},svg);
  svg.setAttribute('viewBox',`${cx-w/2} ${-cy-h/2} ${w} ${h}`);
  const fs=Math.max(.9,w/28);
  for(const q of c.pins){
    if(q.n==='1')el('circle',{cx:q.x,cy:-q.y,r:Math.max(q.w,q.h)/2+.5,fill:'none',stroke:'#ffd24d','stroke-width':.35},svg);
    el('text',{x:q.x,y:-q.y-Math.max(q.w,q.h)/2-.6,'font-size':fs,'text-anchor':'middle',fill:'#fff',stroke:'#000','stroke-width':fs*.2,'paint-order':'stroke',transform:`rotate(-35 ${q.x} ${-q.y-Math.max(q.w,q.h)/2-.6})`},svg).textContent=q.n+' '+q.net;}
  el('text',{x:cx,y:-y0+fs*2,'font-size':fs*1.5,'text-anchor':'middle',fill:'#ffd24d','font-weight':'bold',stroke:'#000','stroke-width':fs*.2,'paint-order':'stroke'},svg).textContent=j;}
function mini(svg,j){
  const [x0,y0,x1,y1]=D.conns[j].bb;
  svg.setAttribute('viewBox','-2 -112 154 116');
  el('use',{href:'#bg'},svg);
  for(const k in D.conns){if(k===j)continue;const b=D.conns[k].bb;          // 其他插座淡淡标出位号
    el('text',{x:(b[0]+b[2])/2,y:-(b[1]+b[3])/2+1,'font-size':3,'text-anchor':'middle',fill:'#8fb',opacity:.55,stroke:'#000','stroke-width':.3,'paint-order':'stroke'},svg).textContent=k}
  el('rect',{x:x0-1.5,y:-y1-1.5,width:x1-x0+3,height:y1-y0+3,fill:'rgba(255,59,59,.18)',stroke:'#ff3b3b','stroke-width':1.1,rx:1},svg);
  el('circle',{cx:(x0+x1)/2,cy:-(y0+y1)/2,r:Math.max(x1-x0,y1-y0)/2+6,fill:'none',stroke:'#ff3b3b','stroke-width':.6,'stroke-dasharray':'2 1.5'},svg);
  el('text',{x:(x0+x1)/2,y:-y1-4,'font-size':6,'text-anchor':'middle',fill:'#ff5252','font-weight':'bold',stroke:'#000','stroke-width':.6,'paint-order':'stroke'},svg).textContent=j;
  el('text',{x:75,y:-104.5,'font-size':4.2,'text-anchor':'middle',fill:'#ddd'},svg).textContent='整板（螺丝端子那排在下面）';}
function diagram(svg,lk){
  const c=D.conns[lk.j],keys=Object.keys(c.nets).sort((a,b)=>a-b),n=keys.length,rowH=34,top=46,H=top+n*rowH+40,W=900;
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
  const xB=10,wB=170,xD=W-260,wD=250,xS=lk.sheath?440:null;
  el('rect',{x:xB,y:top-30,width:wB,height:n*rowH+40,rx:8,fill:'#1d3b28',stroke:'#4caf50'},svg);
  el('text',{x:xB+wB/2,y:top-12,'font-size':15,'text-anchor':'middle',fill:'#9fd39f','font-weight':'bold'},svg).textContent='控制板 '+lk.j+(c.rev?'（焊反）':'');
  el('rect',{x:xD,y:top-30,width:wD,height:n*rowH+40,rx:8,fill:'#3b2a1d',stroke:'#ff9800'},svg);
  el('text',{x:xD+wD/2,y:top-12,'font-size':14,'text-anchor':'middle',fill:'#ffcc80','font-weight':'bold'},svg).textContent=lk.dev.length>18?lk.dev.slice(0,18)+'…':lk.dev;
  if(xS){el('text',{x:(xB+wB+xS)/2,y:top-12,'font-size':12.5,'text-anchor':'middle',fill:'#bbb'},svg).textContent=lk.cable+'（巴士里）';
    el('text',{x:(xS+xD)/2,y:top-12,'font-size':12.5,'text-anchor':'middle',fill:'#bbb'},svg).textContent=lk.sheath[0]+'　约 '+lk.sheath[1];
    el('line',{x1:xS,y1:top-24,x2:xS,y2:top+n*rowH,stroke:'#888','stroke-dasharray':'4 4'},svg);
    el('text',{x:xS,y:top+n*rowH+22,'font-size':12.5,'text-anchor':'middle',fill:'#ff8a65'},svg).textContent='接头：车尾出口里面，焊 + 热缩管，前后错开 1–2cm';}
  else el('text',{x:(xB+wB+xD)/2,y:top-12,'font-size':12.5,'text-anchor':'middle',fill:'#bbb'},svg).textContent=lk.cable;
  keys.forEach((k,i)=>{const y=top+i*rowH+12,p=lk.pins[k],net=c.nets[k];
    el('circle',{cx:xB+wB-14,cy:y,r:6,fill:k==='1'?'#ffd24d':'#d8b04a',stroke:'#000'},svg);
    el('text',{x:xB+12,y:y+5,'font-size':14,fill:'#fff'},svg).textContent=k+'　'+net;
    if(!p){el('text',{x:xB+wB+14,y:y+5,'font-size':13,fill:'#777'},svg).textContent='不接';return}
    const [dname,dcol,_n,scol]=p;
    if(xS){el('line',{x1:xB+wB-8,y1:y,x2:xS,y2:y,stroke:'#cfcfcf','stroke-width':3},svg);
      el('circle',{cx:xS,cy:y,r:5,fill:'#ff8a65'},svg);
      el('line',{x1:xS,y1:y,x2:xD-60,y2:y,stroke:scol,'stroke-width':6},svg);
      el('line',{x1:xD-60,y1:y,x2:xD,y2:y,stroke:dcol||scol,'stroke-width':4},svg);
      el('text',{x:(xS+xD-60)/2,y:y-6,'font-size':11.5,'text-anchor':'middle',fill:'#ccc'},svg).textContent=scol==='#e53935'?'红':scol==='#222222'?'黑':scol==='#666666'?'不用':scol==='#f2c200'?'第 3 色（你记）':'第 4 色（你记）';}
    else el('line',{x1:xB+wB-8,y1:y,x2:xD,y2:y,stroke:dcol||'#cfcfcf','stroke-width':4},svg);
    el('text',{x:(xB+wB+(xS||xD))/2,y:y-6,'font-size':11.5,'text-anchor':'middle',fill:'#9ad'},svg).textContent=net;
    el('circle',{cx:xD+10,cy:y,r:5,fill:'#ffcc80'},svg);
    el('text',{x:xD+22,y:y+5,'font-size':13.5,fill:'#fff'},svg).textContent=dname;});
}
function show(){
  const s=D.steps.find(x=>x.id===cur),B=document.getElementById('body');
  document.getElementById('head').innerHTML=`<h1>${/^\d/.test(s.id)?'第 '+s.id+' 步':'先做'}　${s.title}</h1><small style="color:#9fd39f">${s.phase}</small>`;
  B.innerHTML='';
  for(const lk of s.links){const c=D.conns[lk.j];
    const d=document.createElement('div');d.className='lk';
    d.innerHTML=`<div style="width:100%;font-size:16px"><b style="color:#ffd24d;font-size:19px">${lk.j}</b>　${c.value}　→　<b>${lk.dev}</b>　<small style="color:#aaa">（${lk.where}）</small>${c.rev?'<span class="rev">焊反插座：按焊盘名认线</span>':(c.value.startsWith('XH')?'<span class="ok">方向正常</span>':'')}</div>`;
    const m=el('svg',{class:'mini',preserveAspectRatio:'xMidYMid meet'});mini(m,lk.j);d.appendChild(m);
    const b=el('svg',{class:'brd',preserveAspectRatio:'xMidYMid meet'});board(b,lk.j);d.appendChild(b);
    const g=document.createElement('div');g.className='dia';const ds=el('svg',{width:'100%'});diagram(ds,lk);g.appendChild(ds);
    const nt=document.createElement('div');nt.className='note';
    nt.innerHTML=`<b>线：</b>${lk.cable}${lk.sheath?' → 接头 → '+lk.sheath[0]+'，估计 '+lk.sheath[1]+'（加了 15cm 余量；装好箱子用绳子量一根核对）':'，不用护套线；多出来的在车里绕一圈扎好'}。${lk.note?'<br>'+md(lk.note):''}`;
    g.appendChild(nt);d.appendChild(g);B.appendChild(d)}
  if(s.special==='switch'){const x=document.createElement('div');x.className='box';
    x.innerHTML=`<b>方向开关 MTS-402（四刀双掷，12 个脚 = 4 组 × 3）</b>：每组中间是公共脚，两边各接一档。哪一档接通哪一排，<b>用万用表量</b>（拨动开关一般是柄朝上、接通下面那排，以实测为准）。
    <table class="sw"><tr><th>组</th><th>公共脚</th><th>补水档那边</th><th>排水档那边</th></tr>
    <tr><td>1</td><td>泵电机 +</td><td>J23.1（12V）</td><td>J23.2（PUMP_LS）</td></tr>
    <tr><td>2</td><td>泵电机 −</td><td>J23.2（PUMP_LS）</td><td>J23.1（12V）</td></tr>
    <tr><td>3</td><td>J22.1（PUMP_EN_R）</td><td>高水位浮球一头；浮球另一头 → J22.2（PUMP_G）</td><td>直接 → J22.2（PUMP_G）</td></tr>
    <tr><td>4</td><td>J22.3（PUMP_DIR）</td><td>J22.4（GND）</td><td>不接</td></tr></table>`;B.appendChild(x)}
  const t=document.createElement('div');t.className='box';
  t.innerHTML=`${s.nosolder?"":`<b>焊法：</b>先套热缩管再焊；线头剥 8–10mm（对接）或 3mm（焊盘），先上锡；对接的接头前后错开 1–2cm，Ø2 热缩管包每个接头、Ø8–10 包整段。焊完量：每根两头通，任意两根之间不通；插上板子后 3V3 / 5V / 12V 对地不短路。<br>
  `}<b>测：</b>${md(s.test)}<br><b>告诉我：</b>${s.feedback}（接好说一声，我来读串口）`;B.appendChild(t);
  document.querySelector('.s.sel')?.scrollIntoView({block:'nearest'})}
document.onkeydown=e=>{const i=D.steps.findIndex(x=>x.id===cur);
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){const k=Math.max(0,Math.min(D.steps.length-1,(i<0?0:i+(e.key==='ArrowRight'?1:-1))));cur=D.steps[k].id;render();show()}};
if(D.steps.some(x=>x.id===location.hash.slice(1)))cur=location.hash.slice(1);
render();if(cur)show();
</script></body></html>"""

if __name__ == "__main__":
    main()
