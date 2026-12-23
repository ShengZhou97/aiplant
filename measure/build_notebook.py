"""实验记录网页：读 measure/ 里的数据表 → 生成 measure/index.html（一个文件，双击就能打开）。

运行：.venv/Scripts/python.exe -X utf8 measure/build_notebook.py
改数据：改各文件夹里的 csv，再跑一次。网页里的 PTC 数字从原始记录现算；示意图是 AI 照接线和对话画的，不按比例（写了“按比例”的除外）。
"""
from __future__ import annotations

import csv
import html
import json
import re
from pathlib import Path

M = Path(__file__).parent


def rows(rel: str) -> list[dict]:
    return list(csv.DictReader(open(M / rel, encoding="utf-8-sig")))


def e(s) -> str:
    return html.escape(str(s))


def table(rs: list[dict], cols: list[str] | None = None, cls: str = "") -> str:
    cols = cols or list(rs[0])
    def cell(c, v):
        if c == "对不对":
            k = {"对": "ok", "错": "bad"}.get(v, "na")
            return f'<td><span class="tag {k}">{ {"对": "✓ 对", "错": "✕ 错"}.get(v, "—") }</span></td>'
        return f"<td>{e(v)}</td>"
    return (f'<div class="scroll"><table class="{cls}"><thead><tr>' + "".join(f"<th>{e(c)}</th>" for c in cols) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(cell(c, r[c]) for c in cols) + "</tr>" for r in rs) + "</tbody></table></div>")


# ---------- 画图小工具 ----------
def T(x, y, s, cls="", a="start"):
    return f'<text x="{x}" y="{y}" text-anchor="{a}" class="{cls}">{e(s)}</text>'


def box(x, y, w, h, cls="part", r=6):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" class="{cls}"/>'


def wire(pts, c="sig"):
    return f'<polyline points="{" ".join(f"{a},{b}" for a, b in pts)}" class="w {c}"/>'


def dot(x, y, c="pin"):
    return f'<circle cx="{x}" cy="{y}" r="4" class="{c}"/>'


def res(x, y, label, vert=False, hot=False, side=1):
    """电阻，中心在 (x, y)。"""
    w, h = (14, 36) if vert else (36, 14)
    lab = T(x + side * 14, y + 4, label, "s b" if hot else "s", "start" if side > 0 else "end") if vert else T(x, y - 13, label, "s b" if hot else "s", "middle")
    return f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" class="res{" hot" if hot else ""}"/>' + lab


def svg(w, h, body, title):
    return f'<figure><div class="scroll"><svg viewBox="0 0 {w} {h}" style="min-width:{min(w, 640)}px" role="img" aria-label="{e(title)}">{body}</svg></div><figcaption>{e(title)}</figcaption></figure>'


# ---------- 1. PTC ----------
raw = [l.split("\t") for l in (M / "2026-12-18_ptc/PTC20261218_all.tsv").read_text(encoding="utf-8").splitlines()[1:]]
def secs(t): h, m, s = t.strip("?").split(":"); return int(h) * 3600 + int(m) * 60 + int(s)
pts, off = [], None
for r in raw:
    if len(r) > 2 and re.fullmatch(r"-?\d+\.\d+", r[2]) and re.fullmatch(r"\d+:\d+:\d+\??", r[0]):
        pts.append((secs(r[0]), float(r[2]), r[0].endswith("?")))
    if any("断电" in c for c in r): off = secs("08:44:06")
# 汇总表只到 09:10:43，最后几分钟用接续文件补齐
for l in (M / "2026-12-18_ptc/PTC20261218_cont.txt").read_text(encoding="utf-8").splitlines():
    m = re.match(r"(\d+:\d+:\d+)\t.*当前\s+([-\d.]+)", l)
    if m and secs(m[1]) > pts[-1][0]:
        pts.append((secs(m[1]), float(m[2]), False))
heat = [p for p in pts if p[0] <= off]
t0 = min((p for p in pts if p[2]), key=lambda p: p[1])          # 读数最低点 ≈ 开始升温
tmax = max(pts, key=lambda p: p[1])
last = [p[1] for p in heat if p[0] > off - 300]
stable = sum(last) / len(last)
hm = lambda s: f"{s // 3600:02d}:{s % 3600 // 60:02d}"
X0, X1, W, H = secs("08:05:00"), secs("09:15:00"), 860, 330
fx = lambda s: 50 + (s - X0) / (X1 - X0) * (W - 70)
fy = lambda v: 290 - v / 60 * 260
segs = [[]]
for i, p in enumerate(pts):
    if i and p[0] - pts[i - 1][0] > 30:
        segs.append([])
    segs[-1].append(p)
path = "".join('<path class="line" d="M' + " L".join(f"{fx(s):.1f},{fy(v):.1f}" for s, v, _ in sg[::3] + [sg[-1]]) + '"/>' for sg in segs)
grid = "".join(f'<line class="grid" x1="50" x2="{W - 20}" y1="{fy(v)}" y2="{fy(v)}"/>' + T(42, fy(v) + 4, v, "s mu", "end") for v in range(0, 61, 10))
grid += "".join(T(fx(secs(f"{t}:00")), 312, t, "s mu", "middle") for t in ("08:10", "08:20", "08:30", "08:40", "08:50", "09:00", "09:10"))
gap0, gap1 = segs[0][-1][0], segs[1][0][0]
chart_ptc = (f'<figure class="chart" id="ptc"><p class="ct">挂耳温度（°C）</p><div class="scroll"><svg viewBox="0 0 {W} {H}" style="min-width:640px" role="img" aria-label="PTC 挂耳温度随时间变化">{grid}{path}'
             + f'<line class="ref" x1="{fx(off):.1f}" x2="{fx(off):.1f}" y1="22" y2="290"/>' + T(fx(off) + 6, 30, "08:44 断电", "s")
             + T((fx(gap0) + fx(gap1)) / 2, fy(56), "没有记录", "s mu", "middle") + T((fx(gap0) + fx(gap1)) / 2, fy(56) + 14, f"约 {round((gap1 - gap0) / 60)} 分钟", "s mu", "middle")
             + f'<circle class="pt" cx="{fx(tmax[0]):.1f}" cy="{fy(tmax[1]):.1f}" r="4.5"/>' + T(fx(tmax[0]) - 8, fy(tmax[1]) - 10, f"最高 {tmax[1]:.1f}", "s b", "end")
             + '<line class="cross" y1="20" y2="290" hidden/><circle class="pt cur" r="4.5" hidden/></svg></div><output class="tip" hidden></output>'
             + f'<figcaption>2026-12-18，每 2 秒读一次。08:20 前的钟点是按文件最后一行倒推的。</figcaption></figure>')
ptc_data = [[p[0], p[1]] for p in pts[::3]]

wd_ptc = svg(820, 330, "".join([
    box(20, 40, 190, 190), T(35, 65, "ESP32-S3 开发板", "b"), T(35, 84, "只插 USB，没装控制板", "s mu"),
    T(200, 121, "3V3", "s", "end"), T(200, 161, "GPIO21", "s", "end"), T(200, 201, "GND", "s", "end"),
    wire([(210, 117), (445, 117), (470, 152)], "red"), wire([(210, 157), (470, 157)], "yel"), wire([(210, 197), (445, 197), (470, 162)], "blk"),
    wire([(300, 117), (300, 157)], "yel"), res(300, 137, "4.7 kΩ", True),
    dot(210, 117), dot(210, 157), dot(210, 197), dot(300, 117), dot(300, 157),
    T(395, 110, "红", "s mu"), T(395, 150, "黄（数据）", "s mu"), T(395, 190, "黑", "s mu"),
    '<path class="w sheath" d="M470,157 H560"/>', T(516, 184, "DS18B20", "s", "middle"), T(516, 201, "防水探头", "s", "middle"),
    box(556, 146, 60, 22, "metal", 11), box(570, 136, 34, 42, "tape", 3), T(587, 128, "胶带贴住", "s", "middle"),
    box(585, 178, 40, 26, "lug", 3), box(625, 160, 130, 62, "ptc", 3),
    "".join(f'<line class="fin" x1="{635 + i * 10}" x2="{635 + i * 10}" y1="166" y2="216"/>' for i in range(12)),
    box(755, 178, 40, 26, "lug", 3), T(690, 150, "PTC 12V 50W", "s b", "middle"), T(602, 222, "挂耳", "s", "middle"),
    box(560, 270, 130, 42), T(625, 296, "12V 电源", "b", "middle"),
    wire([(690, 283), (760, 283), (760, 204)], "red"), wire([(690, 299), (780, 299), (780, 204)], "blk"),
    T(20, 268, "两套电分开：程序只读温度，", "s"), T(20, 286, "不控制 PTC。开关 PTC 靠人手通断 12V。", "s"),
    T(20, 304, "风扇没开。", "s"),
])[0:], "接线图：探头贴在 PTC 的塑料挂耳上（打印件就固定在这里）。4.7 kΩ 上拉是测试说明里建议的，当天接没接没有记录。")

# ---------- 2. 浮球（按比例：1mm = 6px）----------
k, ox, oy = 6, 190, 70
fl = "".join([
    box(ox - 24, oy - 41, 48, 60, "thread", 2), T(ox + 42, oy - 8, "M8 螺纹", "s"),
    box(ox - 33, oy + 19, 66, 24, "metal", 3), T(ox + 42, oy + 37, "六角", "s"),
    box(ox - 9, oy + 43, 18, 30 * k, "rod", 2),
    box(ox - 60, oy + 43 + 28, 120, 56, "float", 8), T(ox, oy + 43 + 62, "浮子 Ø20", "s", "middle"),
])
wy = oy + 43 + 6 * k
fl += (f'<rect x="20" y="{wy}" width="340" height="{330 - wy}" class="water"/><line x1="20" x2="360" y1="{wy}" y2="{wy}" class="wl"/>'
       + f'<line class="dim" x1="{ox + 95}" x2="{ox + 95}" y1="{oy + 43}" y2="{wy}"/><line class="dim" x1="{ox + 35}" x2="{ox + 105}" y1="{oy + 43}" y2="{oy + 43}"/>'
       + T(ox + 108, oy + 43 + 22, "约 6 mm", "b") + T(30, wy + 18, "水面", "s")
       + T(420, 90, "怎么测的", "b") + T(420, 116, "1. 浮球竖直拿着，慢慢放进水里", "s") + T(420, 138, "2. 开关一动作就停住", "s")
       + T(420, 160, "3. 量水面到螺纹根部的距离", "s") + T(420, 200, "原来按照片估是 16 mm，差了 10 mm。", "s")
       + T(420, 222, "浮子几乎全泡进水里，开关才动作。", "s"))
wd_float = svg(760, 330, fl, "示意图：开关动作那一刻的水面位置。6 mm 和浮子大小按比例画，浮子的高低是示意。")

# ---------- 3. 控制板 ----------
st = [("1", "不插 ESP32，不通电", "万用表量电阻", "12V / 5V / 3.3V", "对地都不短路"), ("2", "接 12V，不插 ESP32", "万用表串进 12V", "总电流 50 µA", "5V 正常"),
      ("3", "插上 ESP32", "", "3.3V 正常", "灯亮"), ("4", "只插 USB", "烧自测程序", "207 项全过", "IO 扩展读得到")]
bd = ""
for i, (n, a, b, c, d) in enumerate(st):
    x = 14 + i * 204
    bd += box(x, 40, 184, 170) + f'<circle cx="{x + 24}" cy="66" r="13" class="num"/>' + T(x + 24, 71, n, "s inv", "middle") + T(x + 44, 71, a, "s b") + T(x + 16, 104, b, "s mu")
    bd += T(x + 16, 146, c, "b") + T(x + 16, 172, "✓ " + d, "s")
    if i < 3: bd += f'<path class="arrow" d="M{x + 187},125 h14 m-5,-5 l5,5 l-5,5"/>'
wd_board = svg(830, 226, bd, "上电顺序：先确认不短路，再不带 ESP32 上电，最后才插 ESP32。")
wd_board2 = svg(820, 210, "".join([
    box(20, 50, 150, 110), T(95, 100, "12V 电源", "b", "middle"), box(290, 40, 150, 60), T(365, 66, "万用表", "b", "middle"), T(365, 86, "电流挡：50 µA", "s", "middle"),
    box(580, 40, 220, 130), T(690, 76, "控制板", "b", "middle"), T(690, 98, "ESP32 没插", "s mu", "middle"),
    wire([(170, 70), (290, 70)], "red"), wire([(440, 70), (580, 70)], "red"), wire([(170, 145), (580, 145)], "blk"),
    dot(170, 70), dot(290, 70), dot(440, 70), dot(580, 70), dot(170, 145), dot(580, 145), T(230, 60, "+", "b", "middle"), T(375, 136, "GND", "s mu", "middle"),
]), "第 2 步接线图：万用表串在 12V 正极里，量整块板的电流。")

# ---------- 4. 漏水 ----------
wd_leak = svg(880, 400, "".join([
    box(16, 30, 260, 330, "board", 10), T(30, 54, "控制板", "b"),
    box(32, 76, 92, 210), T(78, 98, "ESP32", "s b", "middle"), T(116, 139, "GPIO48", "s", "end"), T(116, 229, "I²C", "s", "end"),
    box(156, 112, 100, 50), T(206, 134, "Q1 电源开关", "s", "middle"), T(206, 151, "拉低 = 通电", "s mu", "middle"),
    box(156, 204, 100, 50), T(206, 226, "PCF8574", "s", "middle"), T(206, 243, "P1 读结果", "s mu", "middle"),
    wire([(124, 135), (156, 135)]), wire([(124, 225), (156, 225)]),
    wire([(256, 135), (330, 135)], "red"), wire([(276, 185), (330, 185)], "blk"), wire([(256, 235), (330, 235)], "yel"),
    dot(330, 135), dot(330, 185), dot(330, 235), box(322, 118, 16, 134, "conn", 3), T(330, 108, "J13", "s b", "middle"),
    T(346, 128, "1  VCC", "s mu"), T(346, 178, "2  GND", "s mu"), T(346, 228, "3  DO", "s mu"),
    wire([(338, 135), (440, 135)], "red"), wire([(338, 185), (440, 185)], "blk"), wire([(338, 235), (440, 235)], "yel"),
    box(440, 60, 250, 270, "board", 10), T(454, 84, "比较器小板（LM393）", "b"),
    # 上拉 + AO
    wire([(440, 135), (640, 135)], "red"), wire([(620, 135), (620, 200)], "red"), res(620, 160, "100 kΩ", True, True, -1), T(606, 180, "原来 10 kΩ", "s mu", "end"),
    wire([(620, 200), (740, 200)]), dot(620, 200), T(628, 192, "AO", "s b"),
    # 比较器
    '<path class="part" d="M570,205 L570,275 L510,240 Z"/>', T(562, 226, "+", "s", "end"), T(562, 266, "−", "s", "end"),
    wire([(620, 200), (620, 221), (570, 221)]), wire([(570, 261), (600, 261)]), wire([(510, 240), (470, 240), (470, 235), (440, 235)], "yel"),
    T(576, 215, "5", "s mu"), T(576, 275, "6", "s mu"), T(506, 232, "7", "s mu", "end"),
    box(600, 250, 74, 24, "pot", 4), T(637, 267, "电位器", "s", "middle"), T(637, 292, "阈值约 1.4 V", "s b", "middle"),
    wire([(440, 185), (455, 185), (455, 312), (740, 312), (740, 240)], "blk"),
    # 探头
    box(740, 170, 120, 100, "probe", 6),
    "".join(f'<line class="tooth" x1="{752 + i * 14}" x2="{752 + i * 14}" y1="{180 if i % 2 == 0 else 194}" y2="{246 if i % 2 == 0 else 260}"/>' for i in range(8)),
    '<line class="tooth" x1="750" x2="838" y1="180" y2="180"/><line class="tooth" x1="764" x2="852" y1="260" y2="260"/>',
    '<ellipse cx="800" cy="222" rx="24" ry="17" class="drop"/>', T(800, 160, "探头（箱底）", "s b", "middle"), T(800, 292, "水连通两排齿", "s", "middle"),
    dot(740, 200), dot(740, 240),
    T(16, 386, "水越多，AO 越低。AO 低于阈值，DO 被拉低，固件就判“漏水”。", "s"),
]), "接线图：固件每 2 秒给小板通一次电，等 500 毫秒读结果，再断电（防止探头电解腐蚀）。")

VX = lambda v: 210 + v / 3.6 * 600
rowsY = {"dry": 70, "wet": 125, "thr": 200, "new": 270}
vc = f'<rect x="{VX(1.8)}" y="30" width="{VX(3.6) - VX(1.8)}" height="270" class="zone"/>' + T(VX(1.8) + 8, 46, "两个输入都在这一边时，LM393 不可靠", "s")
vc += "".join(f'<line class="grid" x1="{VX(v)}" x2="{VX(v)}" y1="30" y2="300"/>' + T(VX(v), 318, f"{v:g} V", "s mu", "middle") for v in (0, .5, 1, 1.5, 2, 2.5, 3, 3.5))
vc += f'<line class="ref" x1="{VX(1.8)}" x2="{VX(1.8)}" y1="30" y2="300"/>'
def mk(row, v, lab, c="s1", dy=-12, a="middle"):
    y = rowsY[row]
    return f'<circle cx="{VX(v):.1f}" cy="{y}" r="6" class="{c}"><title>{e(lab)}</title></circle>' + T(VX(v), y + dy, lab, "s", a)
vc += T(14, 74, "干的 AO", "s b") + T(14, 129, "有水的 AO（10 kΩ）", "s b") + T(14, 204, "试过的阈值", "s b") + T(14, 274, "有水的 AO（100 kΩ）", "s b")
vc += mk("dry", 3.3, "3.3") + mk("wet", 1.6, "1.6") + mk("wet", 2.0, "2.0", dy=-12, a="end") + mk("wet", 2.08, "2.08", dy=-12, a="start")
for v, l2 in ((1.4, "左右，现在用"), (1.7, "湿的来回跳"), (2.08, "时对时错"), (2.6, "干的也报")):
    y = rowsY["thr"]
    vc += f'<rect x="{VX(v) - 6:.1f}" y="{y - 6}" width="12" height="12" class="s2" transform="rotate(45 {VX(v):.1f} {y})"/>'
    up = v in (1.4, 2.08)
    vc += T(VX(v), y - 14 if up else y + 24, f"{v:g} {l2}", "s", "end" if v == 1.4 else "middle" if v == 1.7 else "start")
vc += f'<rect x="{VX(.28):.1f}" y="{rowsY["new"] - 6}" width="{VX(.43) - VX(.28):.1f}" height="12" rx="6" class="est"/>' + T(VX(.5), rowsY["new"] + 4, "估算 0.3–0.4，还没量", "s")
chart_leak = (f'<figure class="chart"><p class="ct">为什么要换电阻：电压对比</p><p class="lg"><i class="k1"></i>量到的 AO <i class="k2"></i>阈值 <i class="k3"></i>估算的 AO</p><div class="scroll"><svg viewBox="0 0 840 330" style="min-width:700px" role="img" aria-label="AO 电压和阈值对比">{vc}</svg></div>'
              '<figcaption>阈值要低于 1.8 V，又要比有水的 AO 高。10 kΩ 时有水的 AO 是 1.6–2.08 V，没有合适的位置。1.8 V = 3.3 − 1.5，是凭记忆写的芯片限制，还没对手册。</figcaption></figure>')

tm = "".join([
    T(14, 60, "小板供电", "s b"), '<path class="w red" d="M130,70 H200 V45 H620 V70 H800"/>',
    T(14, 125, "干的读数", "s b"), '<path class="w sig" d="M130,135 H214 V110 H620 V135 H800"/>',
    T(14, 190, "湿的读数", "s b"), '<path class="w sig" d="M130,200 H800"/>',
    '<line class="ref" x1="200" x2="200" y1="30" y2="215"/><line class="ref" x1="600" x2="600" y1="30" y2="215"/>',
    T(200, 232, "通电 0", "s mu", "middle"), T(600, 232, "500 毫秒：固件读", "s mu", "middle"),
    T(222, 105, "6 毫秒后变高 = 没水", "s"), T(222, 192, "一直低 = 有水", "s"),
    '<path class="w sig thin" d="M214,150 h20 M214,146 v8"/>', T(240, 154, "这之前会假报“有水”，不能读", "s mu"),
])
wd_time = svg(820, 245, tm, "时序图：为什么通电后要等。时间轴不按比例。阈值没调好时，最久见过 201 毫秒才稳定。")

# ---------- 5. 线槽 ----------
tr = rows("2026-12-22_trough/readings.csv")

wd_aht = svg(760, 250, "".join([
    box(20, 30, 190, 190), T(35, 56, "控制板", "b"), T(35, 76, "I²C 总线 0", "s mu"),
    box(202, 72, 16, 134, "conn", 3), T(210, 62, "J7", "s b", "middle"),
    box(520, 60, 200, 150), T(620, 50, "AHT30 模块（箱内）", "b", "middle"), box(640, 110, 44, 44, "metal", 4), T(662, 174, "传感器", "s", "middle"),
    "".join(wire([(210, y), (520, y)], c) + dot(210, y) + dot(520, y) + T(194, y + 5, f"{i + 1} {a}", "s", "end") + T(532, y + 5, b, "s")
            for i, (y, a, b, c) in enumerate([(90, "3V3", "VIN", "red"), (122, "GND", "GND", "blk"), (154, "SCL", "SCL", "yel"), (186, "SDA", "SDA", "sig")])),
]), "接线图：J7 插座焊反了，所以按脚号对，不要按插头方向对。图中线的颜色只为区分。")

# ---------- 网页上录的实验（live/ 存进 records/）----------
def rec_chart(s: dict, data: list[dict]) -> str:
    p = [(float(r["秒"]), float(r[s["key"]])) for r in data if r.get(s["key"])]
    if len(p) < 2:
        return ""
    w, hh, x0, x1 = 820, 210, p[0][0], p[-1][0]
    lo, hi = min(v for _, v in p), max(v for _, v in p)
    half = max((hi - lo) * .6, s["min_span"] / 2)
    step = next((q for q in (.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000) if 2 * half / q <= 5), 50000)
    a, b = ((lo + hi) / 2 - half) // step * step, -(-((lo + hi) / 2 + half) // step) * step
    X = lambda t: 50 + (t - x0) / ((x1 - x0) or 1) * (w - 80)
    Y = lambda v: 175 - (v - a) / (b - a) * 150
    g, q = "", a
    while q <= b + 1e-9:
        g += f'<line class="grid" x1="50" x2="{w - 30}" y1="{Y(q):.1f}" y2="{Y(q):.1f}"/>' + T(42, round(Y(q) + 4, 1), f"{q:.10g}", "s mu", "end")
        q += step
    ts = next((q for q in (5, 10, 20, 30, 60, 120, 300, 600, 1200, 1800, 3600) if (x1 - x0) / q <= 8), 7200)
    t = 0
    while t <= x1:
        g += T(round(X(t), 1), 196, "开始" if t == 0 else f"{t} 秒" if ts < 60 else f"{t // 60} 分", "s mu", "middle")
        t += ts
    if x0 < 0:
        g += f'<line class="ref" x1="{X(0):.1f}" x2="{X(0):.1f}" y1="20" y2="175"/>'
    top = max(p, key=lambda z: z[1])
    line = '<path class="line" d="M' + " L".join(f"{X(t):.1f},{Y(v):.1f}" for t, v in p) + '"/>'
    mark = f'<circle class="pt" cx="{X(top[0]):.1f}" cy="{Y(top[1]):.1f}" r="4.5"/>' + T(round(X(top[0]), 1), round(Y(top[1]) - 10, 1), f"最高 {top[1]:.{s['digits']}f}", "s b", "end" if X(top[0]) > w - 100 else "start" if X(top[0]) < 100 else "middle")
    return (f'<figure class="chart"><p class="ct">{e(s["name"])}（{e(s["unit"])}）</p><div class="scroll"><svg viewBox="0 0 {w} {hh}" style="min-width:560px" role="img" aria-label="{e(s["name"])}随时间变化">{g}{line}{mark}</svg></div>'
            f'<figcaption>开始 {p[0][1]:.{s["digits"]}f}，最高 {hi:.{s["digits"]}f}，最低 {lo:.{s["digits"]}f}，结束 {p[-1][1]:.{s["digits"]}f}。{e(s["part"])}</figcaption></figure>')


def rec_flag(s: dict, data: list[dict]) -> str:
    out, was = [], None
    for r in data:
        v = r.get(s["key"])
        if v and v != was:
            out.append(f'{"第 " + format(max(0, float(r["秒"])), ".0f") + " 秒变成" if was else "开始是"}“{s["on"] if float(v) == s.get("bad", 1) else s["off"]}”')
            was = v
    return f'<li>{e(s["name"])}：{e("，".join(out[:8]))}{"，后面还有 " + str(len(out) - 8) + " 次变化" if len(out) > 8 else "" if len(out) > 1 else "，一直没变"}。</li>' if out else ""


def rec_html() -> str:
    ss = [s for s in json.loads((M / "live/sensors.json").read_text(encoding="utf-8")) if s["tested"] or s.get("wired")]
    out = ""
    for d in sorted((M / "records").glob("*/meta.json"), reverse=True):
        d = d.parent
        m, data = json.loads((d / "meta.json").read_text(encoding="utf-8")), rows(f"records/{d.name}/data.csv")
        fl = "".join(rec_flag(s, data) for s in ss if s["kind"] in ("flag", "button"))
        out += (f'<article id="rec-{e(d.name)}"><p class="date">{e(m["start"])}，录了 {m["seconds"] // 60} 分 {m["seconds"] % 60} 秒</p><h3>{e(m["name"])}</h3>'
                + (f'<p>做法：{e(m["how"])}</p>' if m["how"] else "") + f'<p><b>结果：</b>{e(m["result"]) if m["result"] else "没有写"}</p>' + (f'<p><b>AI 看数据：</b>{e(m["ai_note"])}</p>' if m.get("ai_note") else "")
                + "".join(rec_chart(s, data) for s in ss if s["kind"] == "line") + (f"<ul>{fl}</ul>" if fl else "") + files((f"records/{d.name}/data.csv", "每秒读数")) + "</article>")
    return out or "<p>还没有。打开实时数据网页，点“开始录”或“开始”哈气测试，存好后会出现在这里。</p>"


# ---------- 组装 ----------
def exp(i, date, title, result, state, *parts):
    return f'<section id="{i}"><p class="date">{date}</p><h2>{title}</h2><p class="res-line"><span class="tag {state[0]}">{state[1]}</span> {result}</p>' + "".join(parts) + "</section>"
def h(t): return f"<h3>{t}</h3>"
def ul(*x): return "<ul>" + "".join(f"<li>{a}</li>" for a in x) + "</ul>"
def ol(*x): return "<ol>" + "".join(f"<li>{a}</li>" for a in x) + "</ol>"
def files(*x): return '<p class="files">数据：' + "、".join(f'<a href="{a}">{b}</a>' for a, b in x) + "</p>"
def details(t, b): return f"<details><summary>{t}</summary>{b}</details>"
OK, PART = ("ok", "✓ 完成"), ("warn", "◐ 测了一部分")

dims = rows("dimensions.csv")
body = [
 exp("ptc-exp", "2026-12-18", "PTC 发热片：挂耳有多烫", f"不开风扇，挂耳最高 <b>{tmax[1]:.1f} °C</b>。支架先用 PETG 打。", PART,
  h("为什么测"), "<p>暖风盒的打印件直接贴着 PTC 的挂耳。太烫的话 PETG 会变软，要换 ASA。</p>",
  h("接线"), wd_ptc, h("怎么做"),
  ol("手握探头，看到温度升到 30 °C，确认探头正常。", "探头用胶带贴在挂耳上，风扇不开，接通 12V。", "一直加热到温度不再上升。中途探头松过一次，重新贴紧。", "08:44 断电，继续记录降温。"),
  h("结果"), chart_ptc,
  ul(f"断电前 5 分钟平均 {stable:.1f} °C，最高 {tmax[1]:.2f} °C（{hm(tmax[0])}）。", "探头重新贴紧后，比之前高约 2 °C，所以贴法带来的误差约 ±2 °C。", "当时室温约 13 °C。夏天室温高，挂耳会更烫。", "之前用手摸估约 60 °C，偏高。"),
  details("曲线拟合（给想细看的人）", "<p>升温用两个时间常数的模型拟合：4.2 和 1.0 分钟，平均误差 0.14 °C。</p><p>降温拟合的结果随数据长度变：用前 25 分钟得到 6.2 和 3.4 分钟，用全部 29 分钟得到 7.2 和 2.7 分钟。所以只能说降温的慢时间常数大约 6–7 分钟。</p><p>右图的功率是从曲线倒推的，只有形状，没有实际瓦数，没有量过电流。</p><div class=\"imgs\"><img src=\"2026-12-18_ptc/PTC20261218_fit.png\" alt=\"升温拟合\" loading=\"lazy\"><img src=\"2026-12-18_ptc/PTC20261218_cool_power.png\" alt=\"降温拟合和相对功率\" loading=\"lazy\"></div>"),
  h("还没测"), ul("开风扇时的挂耳温度。超过 60 °C 就把支架换成 ASA。", "铝波纹片表面和出风口的温度（决定温度保险丝选哪种）。", "PTC 的实际电流。"),
  files(("2026-12-18_ptc/PTC20261218.txt", "升温原始记录"), ("2026-12-18_ptc/PTC20261218_cont.txt", "接续和降温原始记录"), ("2026-12-18_ptc/PTC20261218_all.tsv", "合并表"), ("2026-12-18_ptc/fit_heating.py", "升温拟合程序"), ("2026-12-18_ptc/fit_cooling.py", "降温拟合程序"))),
 exp("float-exp", "2026-12-18", "浮球：水到哪里开关才动作", "水面在螺纹根部以下<b>约 6 mm</b> 时动作。", OK,
  h("为什么测"), "<p>浮球吊架的高度要靠这个数算。差几毫米，满水位和低水位就都偏了。</p>",
  h("做法"), wd_float, h("改了什么"), ul("两块托板各往下挪 10 mm，防根罩跟着变长。", "低水位报警点从离箱底 60 mm 抬到 65 mm，让罩底离箱底还有 33 mm。"),
  h("还没测"), ul("装好以后加水复查：水加到离箱底 120 mm 时，高水位浮球应该正好动作。", "量了几次没有记录，下次重复 3 次取平均。"), files(("2026-12-18_float/readings.csv", "读数表"))),
 exp("board-exp", "2026-12-21", "控制板：第一次通电", "没有短路，三路电源正常，固件自测全过。", OK,
  h("为什么测"), "<p>整块板是手工焊的。直接插 ESP32 上电，有连锡就可能烧掉它。</p>",
  h("步骤"), wd_board, wd_board2, h("结果"), table(rows("2026-12-21_board/readings.csv")),
  h("要注意"), ul("焊完 E4 时 12V 对地短路过，原因是 UCC27517 的引脚连锡。它的 1 脚（12V）和 2 脚（GND）紧挨着。", "10 个 4 芯插座焊反了 180°，决定不拆。接线前要逐根量。", "5V 和 3.3V 只记了“正常”，下次把万用表读数写到小数点后两位。"), files(("2026-12-21_board/readings.csv", "读数表"))),
 exp("leak-exp", "2026-12-22", "漏水检测：从时灵时不灵到一滴水就报", "把小板上一颗 10 kΩ 换成 <b>100 kΩ</b> 后，干和湿都读对。", OK,
  h("为什么测"), "<p>水箱漏水时，要马上关掉泵、气泵和加热垫。误报也不行，会把整个箱子停掉。</p>",
  h("接线"), wd_leak, h("怎么找到原因的"),
  ol("一开始滴水能报，但吹干以后还报。转电位器后，又变成有水也不报。", "怀疑固件读早了，等待从 100 改到 500 毫秒，没用。", "写了个测试程序，通电后每 5 毫秒读一次。结果 6 毫秒就稳定了，所以<b>不是读早了</b>。", "量电压：干的 AO 3.3 V，有水约 2 V。AI 让把阈值调到 2.6 V，结果干的也报。<b>这一步是 AI 错了。</b>", "量 LM393 各脚，确认用的是 5、6、7 脚。3.3 V 供电时，它在约 1.8 V 以上比不准，2.6 V 超出了范围。", "阈值降到 1.7 V，干的对了，但 5 滴水才触发，而且来回跳。", "把 AO 的上拉电阻从 10 kΩ 换成 100 kΩ，有水时 AO 更低，阈值就有地方放了。一滴水就报，不再跳。"),
  h("结果"), chart_leak, wd_time, h("每一次试验"), "<p>0 = 没水，1 = 漏水。正式固件复位后的第一次读数不算，因为当时有开机误报的问题（当天已修）。</p>",
  table(rows("2026-12-22_leak/runs.csv"), cls="runs"), details("万用表读数", table(rows("2026-12-22_leak/meter.csv"))),
  h("还没弄清"), ul("换电阻后，有水的 AO（5 脚）还没有量，以后补。阈值（6 脚）人说约 1.4 V，没有记精确读数。", "万用表量一滴水是 300 kΩ，按电压倒推却只有约 10–17 kΩ。水量和测法不同，差这么多的原因没有查。", "探头湿着的时候重启，还没试过。", "营养液比自来水更导电，换成营养液要再试一次。"),
  files(("2026-12-22_leak/runs.csv", "试验表"), ("2026-12-22_leak/meter.csv", "万用表读数"), ("2026-12-22_leak/serial_log.txt", "串口原始输出"))),
 exp("trough-exp", "2026-12-22", "竖线槽卡扣：打了 4 次试件", "第 4 版<b>通过</b>，全套按它打印。", OK,
  h("为什么测"), "<p>线槽全套要打约 8.7 小时。先打 20 mm 的小试件，确认盖板扣得上、晃不掉。</p>",
  h("4 次试件"), table(tr),
  '<figure><div class="scroll"><img class="wide" src="2026-12-22_trough/snap_v4.png" alt="第 4 版卡扣截面" loading="lazy"></div><figcaption>第 4 版卡扣的截面。</figcaption></figure>',
  h("学到什么"), ul("打印时每层 0.2 mm。卡扣的间隙小于一层、或者尺寸不落在层上，就会对不准。", "尺寸取 0.2 的整数倍，间隙至少留 2 层，一次就好了。"), files(("2026-12-22_trough/readings.csv", "试件表"))),
 exp("aht-exp", "2026-12-23", "箱内温湿度 AHT30：接上能不能读到", "能读到，哈气时湿度从 <b>64% 升到 80%</b>，停下后降回来。", PART,
  h("为什么测"), "<p>控温全靠这个传感器。J7 插座焊反了，要确认线没有接错。</p>", h("接线"), wd_aht,
  h("怎么做"), ol("线焊好，插到 J7，控制板只插 USB。", "复位控制板，读 20 秒串口。", "对着传感器哈气两轮，在实时数据网页上看曲线。"),
  h("结果"), table(rows("2026-12-23_aht30/readings.csv")),
  ul("哈气前 11.4 °C、64%；最高 18.6 °C、80%。两轮都有反应，中间没有一次读不到。", "停下约 40 秒后湿度降到 56%，比开始还低。因为传感器还是暖的（16.9 °C），暖空气的相对湿度会低一些，不是坏了。", "网页录的两条，起点偏高（68%、75%）：点“开始”之前读数已经在升了。完整过程看 breath_log.csv。"),
  h("还没测"), ul("旁边放一支温度计，对比温度准不准。"),
  files(("2026-12-23_aht30/readings.csv", "读数表"), ("2026-12-23_aht30/breath_log.csv", "哈气全过程"), ("2026-12-23_aht30/serial_log.txt", "串口原始输出"))),
 exp("out-exp", "2026-12-23", "箱外温湿度 AHT30：接上能不能读到", "能读到，接线是对的。刚插上时 51.9 °C，之后一直在降。", PART,
  h("接线"), "<p>接 J8（I²C 总线 1），顺序和箱内那个一样：1 脚 VIN，2 脚 GND，3 脚 SCL，4 脚 SDA。J8 插座也焊反了，按脚号对。</p>",
  h("结果"), table(rows("2026-12-23_aht30_out/readings.csv")), ul("开头很高，应该是刚焊完的余热：它一路往室温降。这是推断，没有单独验证。"),
  h("还没测"), ul("凉透以后和箱内那个并排放，看两个差多少。"),
  files(("2026-12-23_aht30_out/readings.csv", "读数表"), ("2026-12-23_aht30_out/cooldown.csv", "降温全过程"))),
 exp("sgp-exp", "2026-12-23", "空气质量 SGP41：接上能不能读到", "能读到，哈气时 VOC 信号降了约 <b>3500（12%）</b>，停下约 20 秒后基本回来；之前酒精测试降了约 3000（10%）。", PART,
  h("接线"), "<p>接 J9（I²C 总线 1，和箱外 AHT30 同一条），1 脚 VIN，2 脚 GND，3 脚 SCL，4 脚 SDA。J9 插座焊反了，按脚号对。</p>",
  h("结果"), table(rows("2026-12-23_sgp41/readings.csv")),
  ul("这是传感器的原始信号，没有单位，不是浓度，也不是空气质量指数。只能看它变了多少。", "插的时候板子带着电，固件的 10 秒预热早就过了，第一个数无效。重启板子后预热正常。"),
  h("还没测"), ul("气味和水汽各占多少没有分开测。读数准不准也没有验证，现在只知道它有反应。"),
  files(("2026-12-23_sgp41/readings.csv", "读数表"), ("2026-12-23_sgp41/startup.csv", "开始几分钟的全部读数"))),
 exp("ds-exp", "2026-12-23", "水温探头 DS18B20：接上能不能读到", "能读到，<b>11.69 °C</b>。开始读不到是固件读得太慢，不是焊接问题，已改好。", PART,
  h("接线"), "<p>接 J11，方向正常：1 脚 3V3 接红线，2 脚 GND 接黑线，3 脚数据接黄线。</p>",
  h("怎么做"), ol("正式固件读不到，先烧探头测试程序：读到了，说明探头和线没问题。", "再烧一个对比程序，同一根探头用两种读法各读 50 次。", "正式固件改成读法 A，烧回去再读。"),
  h("结果"), table(rows("2026-12-23_ds18b20/readings.csv")),
  h("还没测"), ul("旁边放一支温度计，对比准不准。手握测试没做：人说探头之前用过，会跟着温度变。"),
  files(("2026-12-23_ds18b20/readings.csv", "读数表"), ("2026-12-23_ds18b20/compare.cpp", "对比程序"))),
 exp("low-exp", "2026-12-23", "低水位浮球：板子读得对不对", "读得对：没水是<b>缺水</b>，倒过来是<b>有水</b>。", PART,
  h("接线"), "<p>接 J12，两根线不分正负。用常开的那个浮球：断开 = 缺水或断线，接通 = 有水。</p>",
  h("怎么做"), ol("人先用万用表量过，浮球是好的。", "浮球已经装进罩子，手推不到，就连盖子一起倒过来，让浮子滑到另一头。", "看板子读数变不变。"),
  h("结果"), table(rows("2026-12-23_low_water/readings.csv")),
  h("还没测"), ul("往水箱加水，看水到多高时从“缺水”变成“有水”。"),
  files(("2026-12-23_low_water/readings.csv", "读数表"))),
 exp("touch-exp", "2026-12-23", "触摸电极：摸钢丝板子知不知道", "知道，捏住时数值是不摸时的<b>约 7 倍</b>，松开就回来。", PART,
  h("原理"), "<p>芯片反复给钢丝充电、放电，量它能装多少电荷（电容）。人体能导电、能存电荷，一碰，数值就变大。不是测电压，所以一根线就够。</p>",
  h("接线"), "<p>接 J14 的 1 脚，一根线接到 316 不锈钢丝。2 脚不用。</p>",
  h("结果"), table(rows("2026-12-23_touch/readings.csv")),
  h("还没测"), ul("钢丝泡进营养液、种上番茄以后摸叶子，信号会弱多少。", "摸 20 次、不摸 20 次，数一数错几次。", "加水时数值会不会突然升高，让板子一直以为在摸。"),
  files(("2026-12-23_touch/readings.csv", "读数表"))),
 exp("btn-exp", "2026-12-23", "按键：按哪个，板子认哪个", "翻页、说话各按 2 次，<b>4 次都对</b>，没有串到别的键。", PART,
  h("接线"), "<p>接 J15（插座焊反了，按脚号对）：1 脚翻页，装在左车灯；3 脚说话，装在右车灯；4 脚是公共地线。2 脚静音没装，手里只有两个按键。</p>",
  h("怎么做"), ol("左键按住 2 秒、松开 2 秒，做 2 次。", "右键同样做 2 次。"),
  h("结果"), table(rows("2026-12-23_buttons/readings.csv")),
  h("还没测"), ul("静音键，等补了按键再测。", "屏幕接上以后，按翻页会不会换页。", "小鸟联网以后，按住说话它听不听。"),
  files(("2026-12-23_buttons/readings.csv", "按键时间"))),
 exp("lcd-exp", "2026-12-23", "屏幕：亮，但是花屏", "<b>CS 和 BL 两根线对调了</b>。按对调后的脚来画，画面正常。", PART,
  h("接线"), "<p>J3：GND、VCC、SCL、SDA。J4：RESET、A0（就是 DC）、CS、BL。屏幕背面印的是 A0，不是 DC。</p>",
  h("怎么找到的"), ol("先猜是信号太快，降速后还是花，猜错了。", "读厂家的原理图：每根信号线都有 4.7 kΩ 上拉，BL 后面是三极管，两种线量起来不一样。", "让板子自己量每根线，发现 CS 像 BL、BL 像信号线。", "把两个脚对换再画，画面就好了。"),
  h("结果"), table(rows("2026-12-23_screen/readings.csv")),
  h("学到什么"), ul("先读厂家资料，再猜原因。", "屏幕能亮不代表 BL 接对：CS 平时是高电平，也能把背光点亮。"),
  files(("2026-12-23_screen/readings.csv", "过程"), ("2026-12-23_screen/line_check.cpp", "量线程序"))),
 exp("co2-exp", "2026-12-23", "CO₂：对着它吹气", "吹气后约 15 秒从 760 升到 5000（顶满量程），约 2 分钟后降回 1000 以下。<b>能升能降，通过</b>。", PART,
  h("接线"), "<p>MH-Z19C 接 J10：Vin、GND、RXD、TXD。要用板上的 5V，所以接了 12V，同时插 USB 读数。</p>",
  h("怎么做"), ol("上电等 2.5 分钟预热，看室内的正常读数。", "对着传感器吹气，然后离开。", "看它能不能升、能不能降回去。"),
  h("结果"), table(rows("2026-12-23_co2/readings.csv")),
  h("要注意"), ul("5000 是它能显示的最大值，真实浓度可能更高。", "没有和别的 CO₂ 表对比过，不知道 760 准不准。"),
  files(("2026-12-23_co2/readings.csv", "关键读数"), ("2026-12-23_co2/curve.csv", "每秒的曲线"))),
 '<section id="recs"><p class="date">自动生成</p><h2>网页上录的实验</h2><p class="res-line">在实时数据网页上点按钮录的，最新的在最前面。</p>' + rec_html() + "</section>",
 f'<section id="dims"><p class="date">2026-12-12 起</p><h2>尺寸总表</h2><p class="res-line">共 {len(dims)} 条。“AI 按照片量”的误差较大，要紧的地方请用卡尺复量。</p><p><label for="q">筛选</label> <input id="q" type="search" placeholder="比如：风扇、浮球、照片"></p>' + table(dims, cls="dims") + files(("dimensions.csv", "dimensions.csv")) + '<p class="files">还要量什么：<a href="../docs/build/measure-list.md">待量清单</a></p></section>',
]
nav = [("ptc-exp", "PTC 温度"), ("float-exp", "浮球动作点"), ("board-exp", "控制板通电"), ("leak-exp", "漏水检测"), ("trough-exp", "线槽卡扣"), ("aht-exp", "箱内温湿度"), ("out-exp", "箱外温湿度"), ("sgp-exp", "空气质量"), ("ds-exp", "水温"), ("low-exp", "低水位浮球"), ("touch-exp", "触摸电极"), ("btn-exp", "按键"), ("lcd-exp", "屏幕"), ("co2-exp", "CO₂"), ("recs", "网页上录的"), ("dims", "尺寸总表")]
css = """
:root{color-scheme:light;--bg:#f6f7f4;--card:#fff;--ink:#1d211c;--mu:#5f675d;--line:#dcdfd8;--s1:#257de0;--s2:#f47230;--red:#d23b3b;--blk:#2b2b2b;--yel:#b98200;--sig:#257de0;--part:#eef1ea;--board:#f8faf6;--ok:#0a7a1b;--bad:#c02c2d;--warn:#8a5a00;--water:#257de022;--acc:#b8322a}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#141613;--card:#1b1e1a;--ink:#ecefe9;--mu:#a3aba0;--line:#363b34;--s1:#338ced;--s2:#e76624;--red:#f0716f;--blk:#c9cec6;--yel:#e0ad2f;--sig:#5aa5f5;--part:#272c25;--board:#20241e;--ok:#4cc95f;--bad:#f28483;--warn:#f0b84a;--water:#338ced33;--acc:#f08a80}}
*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.75 "Microsoft YaHei","PingFang SC",system-ui,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:40px 20px 80px;display:grid;grid-template-columns:168px minmax(0,1fr);gap:40px}
header{grid-column:1/-1}h1{font-size:32px;line-height:1.3;margin:0 0 8px}header p{margin:0;color:var(--mu);max-width:44em}
nav{position:sticky;top:24px;align-self:start;display:flex;flex-direction:column;gap:2px}nav a{color:var(--mu);text-decoration:none;padding:6px 0;font-size:15px}nav a:hover{color:var(--ink);text-decoration:underline}
section{padding:0 0 48px;margin:0 0 48px;border-bottom:1px solid var(--line);scroll-margin-top:20px}section:last-child{border:0}
h2{font-size:24px;line-height:1.35;margin:0 0 8px}h3{font-size:17px;margin:28px 0 8px}.date{color:var(--mu);font-size:14px;margin:0;font-variant-numeric:tabular-nums}.res-line{font-size:17px;margin:0}
p,li{max-width:44em}ul,ol{padding-left:1.4em;margin:8px 0}li{margin:4px 0}a{color:var(--s1)}
figure{margin:12px 0 20px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px;position:relative}figcaption{color:var(--mu);font-size:14px;margin-top:8px}
.scroll{overflow-x:auto}svg{display:block;width:100%;height:auto}svg text{fill:var(--ink);font-size:15px}svg .s{font-size:13px}svg .b{font-weight:700}svg .mu{fill:var(--mu)}svg .inv{fill:var(--card);font-weight:700}
.part{fill:var(--part);stroke:var(--mu);stroke-width:1.2}.board{fill:var(--board);stroke:var(--line);stroke-width:1.5}.conn{fill:none;stroke:var(--ink);stroke-width:1.5}.metal{fill:#b9c0c4;stroke:#7b8387}.lug,.ptc{fill:#3a3d3a;stroke:#6b706a}.fin{stroke:#b9c0c4;stroke-width:3}.tape{fill:#f2c94c;opacity:.6}
.thread{fill:#d8dcde;stroke:#7b8387;stroke-dasharray:3 3}.rod{fill:#d8dcde;stroke:#7b8387}.float{fill:var(--part);stroke:var(--ink);stroke-width:1.5}.water{fill:var(--water)}.wl{stroke:var(--s1);stroke-width:2}.dim{stroke:var(--ink);stroke-width:1.2}
.w{fill:none;stroke-width:2.4;stroke-linejoin:round;stroke-linecap:round}.w.red{stroke:var(--red)}.w.blk{stroke:var(--blk)}.w.yel{stroke:var(--yel)}.w.sig{stroke:var(--sig)}.w.thin{stroke-width:1.2}.w.sheath{stroke:var(--blk);stroke-width:7}
.pin{fill:var(--card);stroke:var(--ink);stroke-width:1.6}.res{fill:var(--card);stroke:var(--ink);stroke-width:1.5}.res.hot{fill:var(--s2);stroke:var(--s2)}.pot{fill:var(--card);stroke:var(--ink)}.probe{fill:var(--board);stroke:var(--mu)}.tooth{stroke:#c8793a;stroke-width:5}.drop{fill:#4ba3f5;opacity:.6}
.num{fill:var(--ink)}.arrow{fill:none;stroke:var(--mu);stroke-width:1.6}
.ct{font-weight:700;margin:0 0 6px}.lg{font-size:13px;color:var(--mu);margin:0 0 4px}.lg i{display:inline-block;width:11px;height:11px;margin:0 5px 0 12px;vertical-align:-1px}.k1{background:var(--s1);border-radius:50%}.k2{background:var(--s2);transform:rotate(45deg)}.k3{border:2px solid var(--s1);border-radius:6px}
.grid{stroke:var(--line)}.line{fill:none;stroke:var(--s1);stroke-width:2;stroke-linejoin:round}.ref{stroke:var(--mu);stroke-width:1.5;stroke-dasharray:6 4}.cross{stroke:var(--mu)}.pt,.s1{fill:var(--s1);stroke:var(--card);stroke-width:2}.s2{fill:var(--s2);stroke:var(--card);stroke-width:2}.est{fill:none;stroke:var(--s1);stroke-width:2}.zone{fill:var(--mu);opacity:.13}
.tip{position:absolute;pointer-events:none;background:var(--ink);color:var(--card);font-size:13px;line-height:1.4;padding:5px 9px;border-radius:5px;white-space:nowrap}[hidden]{display:none!important}
table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.5;font-variant-numeric:tabular-nums}th,td{text-align:left;padding:7px 12px 7px 0;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--mu);font-weight:600;white-space:nowrap}table.runs td:nth-child(-n+6),table.dims td:nth-child(-n+2),table.dims td:nth-child(n+4):nth-child(-n+6){white-space:nowrap}table.dims td:nth-child(4){white-space:normal;min-width:9em}table{min-width:680px}
.tag{font-size:13px;font-weight:700;white-space:nowrap}.res-line .tag{margin-right:6px}.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}.na{color:var(--mu)}
article{margin:28px 0 40px;scroll-margin-top:20px}article h3{font-size:20px;margin:0 0 6px}details{margin:14px 0}summary{cursor:pointer;color:var(--s1)}.files{font-size:14px;color:var(--mu);max-width:none}.imgs img,.wide{max-width:100%;border-radius:4px;display:block;margin:8px 0;background:#fff}
input{font:inherit;padding:6px 10px;border:1px solid var(--mu);border-radius:6px;background:var(--card);color:var(--ink);width:min(320px,70vw)}:focus-visible{outline:2px solid var(--s1);outline-offset:2px}
@media (max-width:820px){.wrap{display:block;padding:24px 16px 60px}nav{position:static;flex-direction:row;flex-wrap:wrap;gap:4px 18px;margin:20px 0 32px}h1{font-size:26px}}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}@media print{nav,input,label{display:none}.wrap{display:block}}
"""
js = """
const D=%s,F=document.querySelector('#ptc'),S=F.querySelector('svg'),C=S.querySelector('.cross'),P=S.querySelector('.cur'),O=F.querySelector('.tip');
const X0=%d,X1=%d,W=%d,fx=s=>50+(s-X0)/(X1-X0)*(W-70),fy=v=>290-v/60*260;
S.addEventListener('pointermove',ev=>{const r=S.getBoundingClientRect(),s=X0+((ev.clientX-r.left)/r.width*W-50)/(W-70)*(X1-X0);let b=D[0];for(const d of D)if(Math.abs(d[0]-s)<Math.abs(b[0]-s))b=d;
const x=fx(b[0]);C.setAttribute('x1',x);C.setAttribute('x2',x);P.setAttribute('cx',x);P.setAttribute('cy',fy(b[1]));for(const n of[C,P])n.removeAttribute('hidden');O.hidden=false;
const p=n=>String(n).padStart(2,'0');O.textContent=p(Math.floor(b[0]/3600))+':'+p(Math.floor(b[0]%%3600/60))+':'+p(b[0]%%60)+'  '+b[1].toFixed(1)+' °C';
const f=F.getBoundingClientRect(),px=r.left-f.left+x/W*r.width;O.style.left=Math.max(4,Math.min(px+10,f.width-O.offsetWidth-4))+'px';O.style.top=(r.top-f.top+fy(b[1])/%d*r.height-38)+'px';});
S.addEventListener('pointerleave',()=>{O.hidden=true;C.setAttribute('hidden','');P.setAttribute('hidden','')});
const q=document.querySelector('#q');q.addEventListener('input',()=>{const t=q.value.trim().toLowerCase();for(const r of document.querySelectorAll('.dims tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(t)});
""" % (json.dumps(ptc_data, separators=(",", ":")), X0, X1, W, H)
page = ('<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>实验记录 · 按需造物 aiplant</title><style>' + css + "</style></head><body><div class=\"wrap\"><header><h1>实验记录</h1>"
        "<p>番茄箱搭建时做过的测量和试验：为什么测、怎么接、看到什么、改了什么。没测的和没弄清的也写在每一节最后。</p><p><a href=\"http://127.0.0.1:8770/live/\">看实时数据</a>（先双击 measure/live/start_live.bat）</p></header><nav aria-label=\"目录\">" + "".join(f'<a href="#{a}">{b}</a>' for a, b in nav) + "</nav><main>" + "".join(body) + "</main></div><script>" + js + "</script></body></html>")
(M / "index.html").write_text(page, encoding="utf-8")
print(f"✅ measure/index.html {len(page) // 1024} KB；PTC 最高 {tmax[1]}（{hm(tmax[0])}），断电前 5 分钟平均 {stable:.2f}，最低点 {t0[1]}，{len(pts)} 点，空档 {(gap1 - gap0) / 60:.1f} 分钟，段数 {len(segs)}")
