"""把 docs/workflow.md 生成网页 docs/workflow.html，英文版 docs/workflow.en.md 生成 docs/workflow.en.html。

用法：python tools/workflow_page.py [--check | --synced]
  --check  只检查网页和示意图是不是和 workflow.md 一致，不写文件

会生成：
  docs/workflow.html            网页（双击就能在浏览器里打开）
  docs/workflow.en.html         英文网页
  docs/img/workflow/*.svg       几张流程示意图（workflow.md 里也引用，在 GitHub 上也能看）；en/ 里是英文版

网页是生成的，不要手改：要改内容就改 workflow.md（图片用 ![说明](文件) 写在每步的“项 / 内容”表下面），
再跑一次这个脚本。图片路径相对 docs/。

改了中文原文，英文也要跟着改：两边的标题、表格行数、图片对不上就报 ❌；
只是文字变了会报 ⚠️，英文改好后运行 --synced 记下“已经对过”（记在 docs/img/workflow/en/source.txt）。
"""

from __future__ import annotations

import hashlib
import html
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SRC = DOCS / "workflow.md"
OUT = DOCS / "workflow.html"
SRC_EN = DOCS / "workflow.en.md"
OUT_EN = DOCS / "workflow.en.html"
IMG = DOCS / "img" / "workflow"
SYNCED = IMG / "en" / "source.txt"
REPO = "https://github.com/ShengZhou97/aiplant/blob/main/"

FONT = "'HarmonyOS Sans SC','Noto Sans SC','Microsoft YaHei',sans-serif"
NUM = "Bahnschrift,'DIN Alternate','Segoe UI',sans-serif"

# ───────── 线条图标（24×24，描边）─────────
ICON = {
    "chat": '<path d="M4 5h16v11H10l-5 4v-4H4z"/><path d="M8 10h8M8 13h5"/>',
    "stamp": '<circle cx="12" cy="12" r="9"/><path d="M7.5 12.5l3 3 6-7"/>',
    "ruler": '<path d="M3 17L17 3l4 4L7 21z"/><path d="M7 13l2 2M10 10l2 2M13 7l2 2"/>',
    "list": '<path d="M9 6h12M9 12h12M9 18h12"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    "loop": '<path d="M4 9a8 8 0 0 1 14-3l2 2M20 15a8 8 0 0 1-14 3l-2-2"/><path d="M20 4v4h-4M4 20v-4h4"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="1.5"/><rect x="9.5" y="9.5" width="5" height="5"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "cart": '<path d="M3 4h2.5l2.2 11h10.6L21 7H6.3"/><circle cx="9" cy="19.5" r="1.4"/><circle cx="17" cy="19.5" r="1.4"/>',
    "wrench": '<path d="M14.5 6.5a4 4 0 0 0-5.2 5.2L3 18l3 3 6.3-6.3a4 4 0 0 0 5.2-5.2l-2.6 2.6-2.3-.4-.4-2.3z"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 6-7"/>',
    "flag": '<path d="M5 21V4M5 4h12l-2.5 4L17 12H5"/>',
    "memory": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.4 2.3c-.6.3-.9.8-.9 1.4v.8M12 17h.01"/>',
    "ask": '<path d="M4 5h16v11H10l-5 4v-4H4z"/><path d="M10 9a2 2 0 1 1 2.6 1.9c-.4.2-.6.5-.6 1M12 14h.01"/>',
    "link": '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
    "cube": '<path d="M12 2.5l8.5 4.8v9.4L12 21.5l-8.5-4.8V7.3z"/><path d="M12 12l8.5-4.7M12 12v9.5M12 12L3.5 7.3"/>',
    "alert": '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/>',
}
STEP_ICON = ["chat", "stamp", "ruler", "list", "loop", "chip", "eye", "cart", "wrench", "chart", "flag"]
CAT_ICON = ["ruler", "memory", "ask", "link", "cube", "eye", "alert"]


def icon(name: str, cls: str = "ico") -> str:
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICON[name]}</svg>')


# ───────── 行内格式 ─────────
def repo_link(href: str) -> str:
    """.md / .py 在网站上只是纯文本，改成指向 GitHub（那里有排版）。"""
    if "://" in href or href.startswith("#") or not re.search(r"\.(md|py|yaml)(#.*)?$", href):
        return href
    return REPO + (href[3:] if href.startswith("../") else "docs/" + href)


def inline(text: str) -> str:
    codes: list[str] = []

    def keep_code(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", keep_code, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{repo_link(m.group(2))}" target="_blank" rel="noopener">{m.group(1)}</a>', text)
    for sym, cls in (("✅", "ok"), ("🟡", "wip"), ("⬜", "todo"), ("❌", "bad")):
        text = text.replace(sym, f'<span class="st {cls}">{sym}</span>')
    text = re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{html.escape(codes[int(m.group(1))])}</code>", text)
    return text


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


# ───────── 把 markdown 切成块 ─────────
def parse_blocks(lines: list[str]) -> list[tuple]:
    blocks, i = [], 0
    while i < len(lines):
        s = lines[i].strip()
        if not s or s == "---":
            i += 1
        elif s.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            blocks.append(("code", "\n".join(lines[i + 1:j])))
            i = j + 1
        elif m := re.match(r"(#{1,3}) (.+)", s):
            blocks.append((f"h{len(m.group(1))}", m.group(2)))
            i += 1
        elif s.startswith("!["):
            figs = []
            while i < len(lines) and (m := re.match(r"!\[([^\]]*)\]\(([^)]+)\)", lines[i].strip())):
                figs.append((m.group(1), m.group(2)))
                i += 1
            blocks.append(("figs", figs))
        elif s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c) for c in r)]
            blocks.append(("table", rows))
        elif s.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append(("quote", [q for q in quote if q]))
        elif re.match(r"[-*] |\d+\. ", s):
            items = []
            while i < len(lines) and re.match(r"\s*([-*] |\d+\. )", lines[i]):
                items.append(re.sub(r"^\s*([-*] |\d+\. )", "", lines[i]))
                i += 1
            blocks.append(("list", items))
        else:
            para = [s]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"\s*(#|\||>|```|!\[|[-*] |\d+\. |---)", lines[i]):
                para.append(lines[i].strip())
                i += 1
            blocks.append(("p", " ".join(para)))
    return blocks


def owner_class(owner: str) -> str:
    o = re.split(r"[（(]", owner.replace("*", ""))[0]   # “人（AI 带着做）”算人负责
    human = "人" in o or "human" in o.lower()
    if human and "AI" in o:
        return "both"
    return "human" if human else "ai"


def render_table(rows: list[list[str]], cls: str = "") -> str:
    out = [f'<div class="tbl-wrap"><table class="{cls}"><thead><tr>']
    out += [f"<th>{inline(c)}</th>" for c in rows[0]]
    out.append("</tr></thead><tbody>")
    for r in rows[1:]:
        out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
    out.append("</tbody></table></div>")
    return "".join(out)


def render_figs(figs, cls: str) -> str:
    out = [f'<div class="figs {cls}">']
    for cap, src in figs:
        kind = "diagram" if src.endswith(".svg") else "photo"
        out.append(f'<figure class="{kind}"><img src="{html.escape(src)}" alt="{html.escape(cap)}" loading="lazy">'
                   f'<figcaption>{inline(cap)}</figcaption></figure>')
    out.append("</div>")
    return "".join(out)


def render_cat_grid(rows: list[list[str]], ui: dict) -> str:
    out = ['<div class="cat-grid">']
    for k, (kind, example, rule) in enumerate(r[:3] for r in rows[1:]):
        out.append(f'<div class="cat"><div class="cat-top">{icon(CAT_ICON[k % len(CAT_ICON)], "cat-ico")}'
                   f'<div class="cat-no">0{k + 1}</div></div><h4>{inline(kind)}</h4>'
                   f'<div class="cat-ex"><span>{ui["example"]}</span>{inline(example)}</div>'
                   f'<div class="cat-rule"><span>{ui["rule"]}</span>{inline(rule)}</div></div>')
    out.append("</div>")
    return "".join(out)


# ───────── 两种语言的界面文字 ─────────
PIT = ("**这次的坑**", "**What went wrong**")
UI = {
    "zh": dict(example="实例", rule="规则", out="产出", gate="关口",
               stats=["个步骤", "个人工拍板关口", "项一键全检", "条规矩", "个真实踩坑", "张图"],
               page=dict(LANG="zh-CN", SRC="docs/workflow.md", HOME="index.html", HOME_T="aiplant 首页",
                         SWITCH='<b>中文</b><a href="workflow.en.html" lang="en">English</a>',
                         COVER_ALT="aiplant 整机渲染", COVER_CAP="案例 1 · aiplant 桌面番茄箱（渲染图，番茄是示意）",
                         F_ALL="全部", F_HUMAN="人负责", F_AI="AI 负责", F_BOTH="人 + AI",
                         PIPE_TIP="鼠标放在圆圈上看产出和关口，点击跳到这一步",
                         FOOT="由 tools/workflow_page.py 从 docs/workflow.md 生成 · 改内容请改 workflow.md 再重新生成 · 点图片可以放大")),
    "en": dict(example="Example", rule="Rule", out="Output", gate="Gate",
               stats=["steps", "steps owned by a human", "automatic checks", "rules", "real mistakes", "pictures"],
               page=dict(LANG="en", SRC="docs/workflow.en.md", HOME="index.en.html", HOME_T="aiplant home",
                         SWITCH='<a href="workflow.html" lang="zh-CN">中文</a><b>English</b>',
                         COVER_ALT="Rendering of the complete aiplant", COVER_CAP="Case 1 · aiplant (rendering; the plant is an illustration)",
                         F_ALL="All", F_HUMAN="Human", F_AI="AI", F_BOTH="Human + AI",
                         PIPE_TIP="Hover over a circle to see its output and gate; click to jump to the step",
                         FOOT="Generated by tools/workflow_page.py from docs/workflow.en.md · Click a picture to enlarge it")),
}

# 示意图里的文字：中文 → 英文（漏翻会报错）
SVG_EN = {
    "人和 AI 的分工": "Who does what",
    "人拍板、动手、付钱；AI 查资料、设计、出图、写检查、记录。每一步只有一个负责方。": "The human decides, builds and pays. AI researches, designs, draws, writes checks and keeps records. One owner per step.",
    "拍板：定方案、选方向": "Decide: choose the plan and direction", "动手：量尺寸、开孔、焊接、组装": "Build: measure, drill, solder, assemble",
    "付款下单（AI 只出下单文件）": "Pay and order (AI only prepares the files)", "审查和验收：签字": "Review, accept and sign off",
    "查资料：每个数都要有来源": "Research: every number has a source", "设计：尺寸、计算、电路、3D": "Design: dimensions, maths, circuit, 3D",
    "出图出表：装配、采购、PCB": "Drawings and lists: assembly, parts, PCB", "写检查脚本、记搭建记录": "Write check scripts, keep the build log",
    "人": "H", "负责": "owns", "关口": "gate",
    "设计只写在数据文件里，图、表、检查都由脚本生成": "The design lives in data files; scripts generate drawings, tables and checks",
    "改一个数 → 重新生成 → 一键全检。改漏了会报 ❌，不会出现“原理图改了、接线表没改”。": "Change a number → regenerate → run all checks. Anything missed shows ❌, so schematic and wiring table cannot drift apart.",
    "所有尺寸": "all dimensions", "每个零件": "every part", "引脚、器件": "pins, components",
    "3D 布局、装配对账": "3D layout, assembly check", "BOM、采购表": "BOM, purchase list", "连接表、原理图、PCB": "netlist, schematic, PCB",
    "3D 预览 + 20 项检查": "3D preview + 20 checks", "装配说明 · 立创下单表": "Assembly · LCSC list", "嘉立创EDA · Gerber": "EasyEDA · Gerber",
    "一键": "check", "全检 ✓": "all ✓", "人改的": "edited by the human", "AI 写的脚本": "scripts written by AI", "自动生成": "generated",
    "第 1 步：先把边界问清楚": "Step 1: ask about the limits first",
    "人只给一句话；AI 要主动问这几件事，答清楚了才进第 2 步定方案。": "The person gives one sentence. AI asks about these points, and only then does step 2 begin.",
    "一句需求": "One sentence", "“桌上种番茄，AI 帮着管”": "“Desk tomatoes, run by AI”",
    "做什么": "What", "人能验收的结果": "a result you can verify", "不做什么": "What not", "对照组？自动 pH？": "control group? auto pH?",
    "多少钱": "How much", "预算 600 元": "budget ¥600", "放哪里、多大": "Where, how big", "桌面 25×25×60": "desk, 25×25×60 cm",
    "手上有什么": "What you have", "3D 打印机、烙铁": "3D printer, iron", "谁用、多久动一次手": "Who, how often", "每周测 pH": "weekly pH test",
    "定": "Plan", "方案": "chosen",
    "回退：后面发现前面的错，退回出错那一步改，再往下重跑检查": "Going back: return to the step with the mistake, fix it, rerun the checks",
    "橙色是这次真实发生的：第 9 步发现小鸟镜头角度错 → 回第 3 步改设计 → 第 6 步改装配 → 一键全检全过。": "Orange really happened: wrong camera angle found in step 9 → design fixed in step 3 → assembly updated in step 6 → all checks passed.",
    "设计": "Design", "按实物改": "Adjust", "装配/PCB": "Assembly", "审查": "Review", "下单": "Order", "搭建": "Build", "数据分析": "Analysis", "验收": "Accept",
    "找不到零件": "no such part", "装不下": "too big", "审查不通过": "not passed", "搭建问题": "build issue", "设计问题": "design issue",
    "这次：第 9 步发现镜头被挡 → 回第 3 步": "Lens blocked in step 9 → back to step 3",
}


def svg_en(svg: str) -> str:
    def swap(m):
        s = html.unescape(m.group(1))
        if s not in SVG_EN and re.search(r"[\u4e00-\u9fff]", s):
            raise SystemExit(f"❌ 示意图里这句还没有英文（tools/workflow_page.py 的 SVG_EN）：{s}")
        return ">" + html.escape(SVG_EN.get(s, s)) + "</text>"
    return re.sub(r">([^<>]*)</text>", swap, svg)


# ───────── 流程示意图（SVG 文件，深蓝底，GitHub 上也能看）─────────
def svg_doc(w: int, h: int, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family="{FONT}">\n'
            '<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
            '<path d="M0 0L10 5L0 10z" fill="#8fb4e6"/></marker>'
            '<marker id="arA" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
            '<path d="M0 0L10 5L0 10z" fill="#ffc04d"/></marker></defs>\n'
            f'<rect width="{w}" height="{h}" rx="14" fill="#0c1d3c"/>\n{body}\n</svg>\n')


def box(x, y, w, h, title, sub="", color="#3fd0ff", fill="#11284f", size=16):
    t = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="{color}" stroke-width="1.5"/>'
         f'<text x="{x + w / 2}" y="{y + (h / 2 if not sub else h / 2 - 6)}" fill="#ffffff" font-size="{size}" '
         f'font-weight="700" text-anchor="middle" dominant-baseline="middle">{html.escape(title)}</text>')
    if sub:
        t += (f'<text x="{x + w / 2}" y="{y + h / 2 + 14}" fill="#9fb6d6" font-size="12" text-anchor="middle" '
              f'dominant-baseline="middle">{html.escape(sub)}</text>')
    return t


def text(x, y, s, color="#9fb6d6", size=13, anchor="start", weight=400):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{html.escape(s)}</text>')


def arrow(x1, y1, x2, y2, color="#8fb4e6", mk="ar", dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" stroke-width="1.6" fill="none" marker-end="url(#{mk})"{d}/>'


def diagram_split() -> str:
    b = [text(40, 44, "人和 AI 的分工", "#ffffff", 20, weight=700),
         text(40, 68, "人拍板、动手、付钱；AI 查资料、设计、出图、写检查、记录。每一步只有一个负责方。", size=13)]
    human = ["拍板：定方案、选方向", "动手：量尺寸、开孔、焊接、组装", "付款下单（AI 只出下单文件）", "审查和验收：签字"]
    ai = ["查资料：每个数都要有来源", "设计：尺寸、计算、电路、3D", "出图出表：装配、采购、PCB", "写检查脚本、记搭建记录"]
    for col, (x, title, color, items) in enumerate(((40, "人", "#ff6fcf", human), (520, "AI", "#3fd0ff", ai))):
        b.append(f'<rect x="{x}" y="92" width="400" height="208" rx="12" fill="#11284f" stroke="{color}" stroke-width="1.5"/>')
        b.append(f'<circle cx="{x + 34}" cy="126" r="16" fill="none" stroke="{color}" stroke-width="2"/>')
        b.append(text(x + 34, 132, title, color, 15, "middle", 700))
        b.append(text(x + 62, 132, "负责" if col == 0 else "负责", "#ffffff", 16, weight=700))
        for k, it in enumerate(items):
            y = 170 + k * 32
            b.append(f'<rect x="{x + 24}" y="{y - 10}" width="6" height="6" fill="{color}"/>')
            b.append(text(x + 42, y - 2, it, "#dde8f7", 14))
    b.append(arrow(446, 196, 512, 196))
    b.append(arrow(512, 214, 446, 214))
    b.append(text(479, 186, "关口", "#ffc04d", 12, "middle", 700))
    return svg_doc(960, 330, "\n".join(b))


def diagram_dataflow() -> str:
    b = [text(40, 44, "设计只写在数据文件里，图、表、检查都由脚本生成", "#ffffff", 20, weight=700),
         text(40, 68, "改一个数 → 重新生成 → 一键全检。改漏了会报 ❌，不会出现“原理图改了、接线表没改”。", size=13)]
    src = [("cad/params.json", "所有尺寸"), ("hardware/bom.yaml", "每个零件"), ("circuit/*.yaml", "引脚、器件")]
    scr = [("layout.py · assembly.py", "3D 布局、装配对账"), ("bom_report · purchase", "BOM、采购表"),
           ("netlist · schematic · pcb", "连接表、原理图、PCB")]
    outs = [("3D 预览 + 20 项检查", ""), ("装配说明 · 立创下单表", ""), ("嘉立创EDA · Gerber", "")]
    for k in range(3):
        y = 100 + k * 76
        b.append(box(40, y, 200, 56, src[k][0], src[k][1], "#ff6fcf", size=14))
        b.append(arrow(244, y + 28, 300, y + 28))
        b.append(box(304, y, 240, 56, scr[k][0], scr[k][1], "#3fd0ff", size=14))
        b.append(arrow(548, y + 28, 604, y + 28))
        b.append(box(608, y, 200, 56, outs[k][0], "", "#7ee787", size=14))
        b.append(f'<path d="M812 {y + 28}C850 {y + 28} 840 216 868 216" stroke="#8fb4e6" stroke-width="1.4" fill="none"/>')
    b.append('<circle cx="900" cy="216" r="34" fill="#0f2f2a" stroke="#7ee787" stroke-width="2"/>')
    b.append(text(900, 212, "一键", "#7ee787", 13, "middle", 700))
    b.append(text(900, 230, "全检 ✓", "#7ee787", 13, "middle", 700))
    b.append(text(40, 342, "人改的", "#ff6fcf", 12))
    b.append(text(304, 342, "AI 写的脚本", "#3fd0ff", 12))
    b.append(text(608, 342, "自动生成", "#7ee787", 12))
    return svg_doc(960, 360, "\n".join(b))


def diagram_brief() -> str:
    b = [text(40, 44, "第 1 步：先把边界问清楚", "#ffffff", 20, weight=700),
         text(40, 68, "人只给一句话；AI 要主动问这几件事，答清楚了才进第 2 步定方案。", size=13)]
    b.append('<path d="M40 110h190v70H100l-26 22v-22H40z" fill="#11284f" stroke="#ff6fcf" stroke-width="1.5"/>')
    b.append(text(135, 140, "一句需求", "#ffffff", 16, "middle", 700))
    b.append(text(135, 162, "“桌上种番茄，AI 帮着管”", "#9fb6d6", 12, "middle"))
    qs = [("做什么", "人能验收的结果"), ("不做什么", "对照组？自动 pH？"), ("多少钱", "预算 600 元"),
          ("放哪里、多大", "桌面 25×25×60"), ("手上有什么", "3D 打印机、烙铁"), ("谁用、多久动一次手", "每周测 pH")]
    for k, (q, ex) in enumerate(qs):
        x, y = 290 + (k % 3) * 186, 96 + (k // 3) * 66
        b.append(box(x, y, 170, 52, q, ex, "#3fd0ff", size=14))
    b.append('<rect x="276" y="86" width="570" height="144" rx="12" fill="none" stroke="#36507a" stroke-dasharray="5 4"/>')
    b.append(arrow(234, 145, 272, 145))
    b.append(arrow(850, 145, 884, 145))
    b.append('<rect x="888" y="112" width="52" height="66" rx="9" fill="#2a1f0b" stroke="#ffc04d" stroke-width="1.5"/>')
    b.append(text(914, 141, "定", "#ffc04d", 15, "middle", 700))
    b.append(text(914, 161, "方案", "#ffc04d", 12, "middle"))
    return svg_doc(960, 240, "\n".join(b))


def diagram_rollback() -> str:
    b = [text(40, 44, "回退：后面发现前面的错，退回出错那一步改，再往下重跑检查", "#ffffff", 20, weight=700),
         text(40, 68, "橙色是这次真实发生的：第 9 步发现小鸟镜头角度错 → 回第 3 步改设计 → 第 6 步改装配 → 一键全检全过。", size=13)]
    names = {3: "设计", 4: "BOM", 5: "按实物改", 6: "装配/PCB", 7: "审查", 8: "下单", 9: "搭建", 10: "数据分析", 11: "验收"}
    xs = {}
    for k, n in enumerate(range(3, 12)):
        x = 40 + k * 100
        xs[n] = x + 40
        color = "#ff6fcf" if n in (7, 8, 9, 11) else "#3fd0ff"
        b.append(box(x, 96, 80, 54, f"{n:02d}", names[n], color, size=16))
        if n < 11:
            b.append(arrow(x + 82, 123, x + 98, 123))
    # (从, 到, 弧深, 说明, 起点偏移, 终点偏移)：偏移让箭头不挤在同一点
    backs = [(4, 3, 40, "找不到零件", -12, -26), (5, 3, 76, "装不下", -12, -12), (7, 4, 112, "审查不通过", -12, 10),
             (10, 9, 40, "搭建问题", -12, 18), (10, 3, 150, "设计问题", 12, 10)]

    def arc(a, z, depth, color, width, dash, mk, so, eo):
        x1, x2 = xs[a] + so, xs[z] + eo
        d = f' stroke-dasharray="{dash}"' if dash else ""
        return (f'<path d="M{x1} 151C{x1} {151 + depth} {x2} {151 + depth} {x2} 155" stroke="{color}" '
                f'stroke-width="{width}" fill="none" marker-end="url(#{mk})"{d}/>'), (x1 + x2) / 2, 151 + depth * .75

    for a, z, depth, lab, so, eo in backs:
        path, mx, my = arc(a, z, depth, "#8fb4e6", 1.3, "5 4", "ar", so, eo)
        b.append(path)
        w = 14 * len(lab) + 16
        b.append(f'<rect x="{mx - w / 2}" y="{my - 10}" width="{w}" height="20" rx="10" fill="#0c1d3c" stroke="#36507a"/>')
        b.append(text(mx, my + 4, lab, "#a9bddb", 12, "middle"))
    path, mx, my = arc(9, 3, 196, "#ffc04d", 2.4, "", "arA", 12, 24)
    b.append(path)
    b.append(f'<rect x="{mx - 150}" y="{my - 14}" width="300" height="28" rx="14" fill="#2a1f0b" stroke="#ffc04d"/>')
    b.append(text(mx, my + 5, "这次：第 9 步发现镜头被挡 → 回第 3 步", "#ffc04d", 13, "middle", 700))
    return svg_doc(960, 330, "\n".join(b))


DIAGRAMS = {"split.svg": diagram_split, "dataflow.svg": diagram_dataflow,
            "brief.svg": diagram_brief, "rollback.svg": diagram_rollback}


# ───────── 主体 ─────────
def build(lang: str = "zh") -> str:
    ui = UI[lang]
    blocks = parse_blocks((SRC if lang == "zh" else SRC_EN).read_text(encoding="utf-8").splitlines())

    title = next(b[1] for b in blocks if b[0] == "h1")
    overview = next(b[1] for b in blocks if b[0] == "table" and b[1][0][:3] in (["#", "步骤", "负责"], ["#", "Step", "Owner"]))
    steps = [dict(no=r[0], name=r[1], owner=r[2], out=r[3], gate=r[4], status=r[5]) for r in overview[1:]]
    intro_q = next((b[1] for b in blocks if b[0] == "quote"), [])

    nav, main = [], []
    section_open = step_open = False
    pit_rows = rules = n_figs = 0
    after_pit = last_kv = False
    cur_h2 = ""

    def close_step():
        nonlocal step_open
        if step_open:
            main.append("</div></article>")
            step_open = False

    for kind, data in blocks:
        if kind == "h1":
            continue
        if kind in ("h2", "h3"):
            after_pit = False
        if kind != "figs":
            last_kv = False          # 配图只跟在紧挨着的“项 / 内容”表后面
        if kind == "h2":
            close_step()
            if section_open:
                main.append("</section>")
            sid = f"sec-{len(nav)}"
            cur_h2 = data
            label = re.sub(r"^\d+\.\s*", "", data)
            num = re.match(r"(\d+)\.", data)
            nav.append((sid, label, num.group(1) if num else "", 2))
            main.append(f'<section id="{sid}"><h2><span class="h2-no">{num.group(1).zfill(2) if num else "··"}</span>{inline(label)}</h2>')
            section_open = True
            continue
        if kind == "h3":
            close_step()
            m = re.match(r"(?:第|Step)\s*(\d+)\s*(?:步)?\s*·\s*(.+)", data)
            if not m:
                main.append(f"<h3>{inline(data)}</h3>")
                continue
            n, name = int(m.group(1)), m.group(2)
            om = re.search(r"[（(]([^）)]*)[）)]", name)
            owner = om.group(1) if om else ""
            short = re.sub(r"[（(].*", "", name).strip()
            st = next((s["status"] for s in steps if s["no"] == str(n)), "")
            nav.append((f"step-{n}", short, str(n), 3))
            main.append(f'<article class="step {owner_class(owner)}{" pending" if re.search("还没做|not done yet", name) else ""}" id="step-{n}">'
                        f'<header><div class="step-ico">{icon(STEP_ICON[(n - 1) % 11])}</div>'
                        f'<div class="step-no">STEP<b>{n:02d}</b></div><div class="step-title">'
                        f'<h3>{inline(short)}</h3><div class="chips"><span class="chip own">{inline(re.split("[，,]", owner)[0])}</span>'
                        f'<span class="chip">{inline(st)}</span></div></div></header><div class="step-body">')
            step_open = True
            continue
        if kind == "figs":
            n_figs += len(data)
            if last_kv and main and main[-1].startswith('<div class="tbl-wrap"><table class="kv"'):
                kv = main.pop()   # “项 / 内容”表和配图并排：左边文字，右边图
                main.append(f'<div class="step-top"><div>{kv}</div>{render_figs(data, "side")}</div>')
            else:
                main.append(render_figs(data, "grid" if len(data) > 1 else "single"))
            last_kv = False
            continue
        if kind == "p":
            after_pit = data.startswith(PIT) and len(data) < 90
            cls = "pit-label" if after_pit else "pit-note" if data.startswith(PIT) else ""
            main.append(f'<p class="{cls}">{inline(data)}</p>')
            continue
        if kind == "table":
            last_kv = False
            if data is overview:
                main.append(render_table(data, "overview"))
            elif cur_h2.startswith("4."):
                main.append(render_cat_grid(data, ui))
            elif after_pit:
                pit_rows += len(data) - 1
                main.append(render_table(data, "pit"))
            elif data[0][0] in ("规矩", "Rule"):
                rules = len(data) - 1
                main.append(render_table(data, "rules"))
            elif data[0][0] in ("项", "Item"):
                main.append(render_table(data, "kv"))
                last_kv = True
            else:
                main.append(render_table(data))
            after_pit = False
            continue
        if kind == "quote":
            if data is not intro_q:          # 开头那段说明已经放在页面顶部
                main.append('<blockquote>' + "<br>".join(inline(q) for q in data) + "</blockquote>")
        elif kind == "list":
            main.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in data) + "</ul>")
        elif kind == "code":
            main.append(f'<pre><span class="prompt">PS&gt;</span> {html.escape(data)}</pre>')
    close_step()
    if section_open:
        main.append("</section>")

    # 一键全检步数：直接读 check_all 的步骤表（再加 pytest 一步）
    spec = importlib.util.spec_from_file_location("check_all", ROOT / "tools/check_all.py")
    ca = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ca)
    n_checks = len(ca.STEPS) + 1

    n_human = sum(owner_class(s["owner"]) == "human" for s in steps)
    stats = list(zip((len(steps), n_human, n_checks, rules, pit_rows, n_figs), ui["stats"]))

    pipeline = []
    for s in steps:
        oc = owner_class(s["owner"])
        stc = "ok" if "✅" in s["status"] else "wip" if "🟡" in s["status"] else "todo"
        no = int(s["no"])
        pipeline.append(
            f'<a class="node {oc} {stc}" href="#step-{no}" data-owner="{oc}">'
            f'<div class="ring">{icon(STEP_ICON[(no - 1) % 11], "ring-ico")}<span>{no:02d}</span></div>'
            f'<div class="nname">{html.escape(s["name"])}</div>'
            f'<div class="nown">{html.escape(s["owner"].replace("*", ""))}</div>'
            f'<div class="tip"><b>{ui["out"]}</b>{inline(s["out"])}<b>{ui["gate"]}</b>{inline(s["gate"])}</div></a>')

    nav_html = "".join(
        f'<a href="#{sid}" class="lv{lv}"><i>{(no.zfill(2) if lv == 3 else no) if no else "·"}</i>{html.escape(label)}</a>'
        for sid, label, no, lv in nav)
    rev = (re.search(r"(\d{4}-\d{2}-\d{2})", " ".join(intro_q)) or [None, ""])[1]

    page = TEMPLATE
    for key, value in ui["page"].items():
        page = page.replace("{{" + key + "}}", value)
    return (page
            .replace("{{TITLE}}", html.escape(title))
            .replace("{{REV}}", rev)
            .replace("{{INTRO}}", re.sub(r"[、,]$", "", "<br>".join(inline(q) for q in intro_q[:2])))
            .replace("{{STATS}}", "".join(f'<div class="stat"><b data-n="{n}">{n}</b><span>{t}</span></div>' for n, t in stats))
            .replace("{{PIPELINE}}", "".join(pipeline))
            .replace("{{NAV}}", nav_html)
            .replace("{{MAIN}}", "\n".join(main)))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="{{LANG}}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<link rel="alternate" hreflang="zh-CN" href="workflow.html"><link rel="alternate" hreflang="en" href="workflow.en.html">
<!-- 由 tools/workflow_page.py 从 {{SRC}} 生成，不要手改 -->
<style>
:root{--bg:#0a1834;--bg2:#0e2248;--panel:rgba(17,40,79,.62);--line:rgba(120,176,255,.20);--cyan:#3fd0ff;--mag:#ff6fcf;
--lime:#7ee787;--amber:#ffc04d;--red:#ff6b81;--txt:#dde8f7;--dim:#8ea4c3;
--sans:"HarmonyOS Sans SC","Noto Sans SC","Microsoft YaHei UI","Microsoft YaHei","PingFang SC",sans-serif;
--num:Bahnschrift,"DIN Alternate","Segoe UI",sans-serif;--mono:"Cascadia Code","JetBrains Mono",Consolas,monospace}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:24px}
body{margin:0;background:linear-gradient(180deg,var(--bg2),var(--bg) 900px) fixed;color:var(--txt);
font:15px/1.8 var(--sans);overflow-x:hidden;-webkit-font-smoothing:antialiased}
body:before{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;
background:radial-gradient(1100px 600px at 80% -10%,rgba(63,208,255,.14),transparent 60%),
radial-gradient(800px 500px at -10% 40%,rgba(255,111,207,.07),transparent 60%),
linear-gradient(rgba(120,176,255,.045) 1px,transparent 1px) 0 0/44px 44px,
linear-gradient(90deg,rgba(120,176,255,.045) 1px,transparent 1px) 0 0/44px 44px}
a{color:var(--cyan);text-decoration:none}
a:hover{text-decoration:underline}
code{font-family:var(--mono);font-size:.84em;color:#bfe9ff;background:rgba(63,208,255,.08);border:1px solid rgba(63,208,255,.18);padding:0 .35em;border-radius:4px}
strong{color:#fff;font-weight:700}

/* ── 顶部 ── */
.top{display:flex;justify-content:space-between;padding:18px 6vw 0;font-size:14px}
.lang a,.lang b{padding:4px 10px}.lang b{color:#fff}
.hero{display:grid;grid-template-columns:1.15fr .85fr;gap:40px;align-items:center;padding:52px 6vw 10px}
.tag{font:600 12px var(--num);letter-spacing:.32em;color:var(--cyan)}
.tag:before{content:"";display:inline-block;width:8px;height:8px;margin-right:10px;background:var(--lime);border-radius:50%;box-shadow:0 0 10px var(--lime);animation:blink 1.6s infinite}
@keyframes blink{50%{opacity:.25}}
.tag em{font-style:normal;color:var(--dim);margin-left:14px;letter-spacing:.12em}
h1{margin:14px 0 12px;font-size:clamp(28px,3.6vw,46px);line-height:1.25;font-weight:800;letter-spacing:.01em;
background:linear-gradient(90deg,#fff 0%,#bfe9ff 45%,var(--cyan) 100%);-webkit-background-clip:text;background-clip:text;color:transparent}
.intro{color:var(--dim);font-size:14px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:26px 0 0}
.stat{padding:12px 16px;background:var(--panel);border:1px solid var(--line);border-radius:10px;position:relative;overflow:hidden}
.stat:after{content:"";position:absolute;left:0;top:0;height:2px;width:100%;background:linear-gradient(90deg,var(--cyan),transparent)}
.stat b{display:block;font:600 34px/1.1 var(--num);color:#fff}
.stat span{font-size:13px;color:var(--dim)}
.cover{position:relative;border-radius:14px;overflow:hidden;border:1px solid var(--line);box-shadow:0 20px 60px -20px rgba(0,0,0,.6),0 0 0 6px rgba(63,208,255,.04)}
.cover img{display:block;width:100%}
.cover span{position:absolute;left:12px;bottom:10px;font:12px var(--sans);color:#3b3b3b;background:rgba(255,255,255,.75);padding:2px 10px;border-radius:20px}

/* ── 流水线（保留第一版的动画）── */
.pipe{padding:10px 6vw 0}
.pipe-head{display:flex;align-items:center;gap:18px;flex-wrap:wrap;margin:34px 0 4px}
.pipe-head h2{margin:0;font:600 15px var(--num);letter-spacing:.24em;color:var(--cyan);border:0;padding:0}
.legend{display:flex;gap:8px;flex-wrap:wrap}
.legend button{font:13px var(--sans);color:var(--txt);background:transparent;border:1px solid var(--line);border-radius:20px;padding:3px 12px;cursor:pointer}
.legend button i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px}
.legend button.on{border-color:var(--cyan);background:rgba(63,208,255,.1)}
.pipe-tip{font-size:12px;color:var(--dim)}
.pipeline{position:relative;display:grid;grid-template-columns:repeat(11,minmax(88px,1fr));gap:6px;padding:26px 4px 14px;overflow-x:auto}
.pipeline:before{content:"";position:absolute;left:3%;right:3%;top:60px;height:2px;background:linear-gradient(90deg,var(--mag),var(--cyan),var(--mag),var(--cyan));opacity:.5}
.pipeline:after{content:"";position:absolute;top:57px;left:3%;width:90px;height:8px;border-radius:8px;background:radial-gradient(closest-side,#fff,var(--cyan),transparent);animation:flow 5s linear infinite;filter:blur(1px)}
@keyframes flow{from{left:3%}to{left:94%}}
.node{position:relative;z-index:1;display:flex;flex-direction:column;align-items:center;text-align:center;color:var(--txt);transition:.25s}
.node:hover{text-decoration:none;transform:translateY(-4px)}
.ring{width:68px;height:68px;border-radius:50%;display:flex;flex-direction:column;align-items:center;justify-content:center;background:#0b1d3d;border:2px solid var(--c);
box-shadow:0 0 16px -4px var(--c),inset 0 0 14px -6px var(--c);color:#fff;position:relative}
.ring-ico{width:22px;height:22px;color:var(--c)}
.ring span{font:600 13px/1 var(--num);margin-top:3px}
.node.ok .ring:after{content:"✓";position:absolute;right:-4px;top:-4px;width:20px;height:20px;border-radius:50%;background:var(--lime);color:#06231a;font-size:12px;font-weight:700;display:grid;place-items:center}
.node.wip .ring{animation:pulse 1.8s infinite}
.node.todo .ring{opacity:.5;border-style:dashed}
@keyframes pulse{50%{box-shadow:0 0 28px 0 var(--c),inset 0 0 16px -4px var(--c)}}
.node.ai{--c:var(--cyan)} .node.human{--c:var(--mag)} .node.both{--c:var(--amber)}
.nname{margin-top:10px;font-size:13px;font-weight:700;line-height:1.35}
.nown{font-size:11px;color:var(--c)}
.node.dim{opacity:.18;filter:grayscale(1)}
.tip{display:none;position:absolute;top:120px;width:250px;left:50%;transform:translateX(-50%);z-index:9;text-align:left;font-size:12px;line-height:1.65;
padding:10px 12px;background:#0d2146;border:1px solid var(--c);border-radius:8px;box-shadow:0 12px 30px -8px rgba(0,0,0,.6)}
.tip b{display:block;color:var(--c);font-size:11px;letter-spacing:.12em;margin-top:4px}
.node:hover .tip{display:block}

/* ── 布局 ── */
.layout{display:grid;grid-template-columns:240px 1fr;gap:36px;padding:30px 6vw 80px}
nav{position:sticky;top:20px;align-self:start;max-height:calc(100vh - 40px);overflow:auto;padding-right:6px;font-size:13px;scrollbar-width:thin;scrollbar-color:#36507a transparent}
nav a{display:flex;gap:10px;align-items:baseline;padding:5px 10px;color:var(--dim);border-left:2px solid transparent;text-decoration:none!important}
nav a i{font:normal 12px var(--num);color:var(--cyan);opacity:.7;min-width:18px}
nav a.lv2{margin-top:10px;color:var(--txt);font-weight:700}
nav a.lv3{padding-left:22px}
nav a.on{color:#fff;border-left-color:var(--cyan);background:linear-gradient(90deg,rgba(63,208,255,.12),transparent)}
main{min-width:0}
section{margin-bottom:56px}
h2{display:flex;align-items:center;gap:14px;font-size:24px;font-weight:800;margin:0 0 18px;padding-bottom:10px;border-bottom:1px solid var(--line)}
.h2-no{font:600 14px var(--num);color:#04172e;background:var(--cyan);padding:2px 9px;border-radius:4px}
h3{font-size:18px}
p{margin:10px 0}
blockquote{margin:0 0 16px;padding:12px 16px;border-left:3px solid var(--mag);background:rgba(255,111,207,.05);color:var(--dim);font-size:14px}
ul{padding-left:20px} li{margin:4px 0}
pre{font-family:var(--mono);background:#061229;border:1px solid var(--line);border-radius:8px;padding:14px 16px;color:var(--lime);overflow:auto}
.prompt{color:var(--mag)}

/* ── 表格 ── */
.tbl-wrap{overflow-x:auto;margin:12px 0 18px;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-weight:700;font-size:13px;color:var(--cyan);background:rgba(63,208,255,.07);padding:9px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:9px 12px;border-bottom:1px solid rgba(255,255,255,.05);vertical-align:top}
tr:last-child td{border-bottom:0}
tbody tr:hover td{background:rgba(63,208,255,.04)}
table.kv thead{display:none}
table.kv td:first-child{width:96px;font-weight:700;color:var(--cyan);white-space:nowrap}
table.rules td:first-child{color:#fff;white-space:nowrap}
html[lang=en] table.rules td:first-child{white-space:normal;width:23%}
.tbl-wrap:has(table.pit){border-color:rgba(255,107,129,.35);background:rgba(60,14,34,.35)}
table.pit th{color:var(--red);background:rgba(255,107,129,.08);border-color:rgba(255,107,129,.25)}
table.pit td:last-child{color:#c9f7d2}
.pit-label{font-weight:700;color:var(--red);margin-top:20px}
.pit-label:before{content:"⚠ "}
.pit-note{border-left:3px solid var(--red);padding:6px 0 6px 14px;background:rgba(255,107,129,.05)}
.pit-note strong:first-child{color:var(--red)}

/* ── 图片：文字准确，图片直观 ── */
.figs{display:grid;gap:14px;margin:14px 0 20px}
.figs.grid{grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}
.figs.single{max-width:900px}
.figs.side{grid-template-columns:1fr;align-content:start;margin:12px 0 18px}
figure{margin:0;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--panel);cursor:zoom-in;transition:.2s}
figure:hover{border-color:var(--cyan);box-shadow:0 0 0 3px rgba(63,208,255,.12)}
figure img{display:block;width:100%;height:auto}
figure.photo img{background:#f6f8fb}
figcaption{padding:8px 12px;font-size:12.5px;line-height:1.6;color:var(--dim);border-top:1px solid var(--line)}
.step-top{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:18px;align-items:start}
.lightbox{position:fixed;inset:0;z-index:50;display:none;align-items:center;justify-content:center;flex-direction:column;gap:12px;background:rgba(4,12,28,.92);padding:4vh 4vw;cursor:zoom-out}
.lightbox.on{display:flex}
.lightbox img{max-width:100%;max-height:84vh;border-radius:8px;background:#f6f8fb}
.lightbox div{color:var(--txt);font-size:14px;max-width:900px;text-align:center}

/* ── 步骤卡 ── */
.step{position:relative;margin:26px 0;padding:22px 24px 12px;border:1px solid var(--line);border-radius:14px;background:var(--panel)}
.step:before{content:"";position:absolute;left:0;top:14px;bottom:14px;width:3px;border-radius:3px;background:var(--c)}
.step.ai{--c:var(--cyan)} .step.human{--c:var(--mag)} .step.both{--c:var(--amber)}
.step.pending{opacity:.75;border-style:dashed}
.step header{display:flex;gap:18px;align-items:center;margin-bottom:8px}
.step-ico{width:52px;height:52px;border-radius:12px;display:grid;place-items:center;border:1px solid var(--c);color:var(--c);background:rgba(255,255,255,.02)}
.step-ico .ico{width:28px;height:28px}
.step-no{font:600 11px var(--num);letter-spacing:.3em;color:var(--c);line-height:1}
.step-no b{display:block;font-size:38px;letter-spacing:0;color:#fff;margin-top:4px}
.step h3{margin:0 0 6px;font-size:22px;font-weight:800}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{font-size:12px;padding:1px 10px;border-radius:20px;border:1px solid var(--line);color:var(--dim)}
.chip.own{border-color:var(--c);color:var(--c)}
.step.hide{display:none}

/* ── 七类坑 ── */
.cat-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:14px}
.cat{position:relative;padding:18px;border:1px solid var(--line);border-radius:12px;background:var(--panel);transition:.25s}
.cat:hover{border-color:var(--cyan);transform:translateY(-3px)}
.cat-top{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
.cat-ico{width:34px;height:34px;color:var(--cyan)}
.cat-no{font:600 28px var(--num);color:rgba(63,208,255,.25)}
.cat h4{margin:0 0 10px;font-size:16px;color:#fff}
.cat-ex,.cat-rule{font-size:13px;margin-top:8px}
.cat span{display:inline-block;font-size:11px;font-weight:700;padding:0 6px;margin-right:8px;border-radius:3px}
.cat-ex span{color:#2a0610;background:var(--red)} .cat-rule span{color:#06231a;background:var(--lime)}

footer{padding:22px 6vw 40px;color:var(--dim);font-size:12px;border-top:1px solid var(--line)}
@media (max-width:1100px){.hero{grid-template-columns:1fr}.step-top{grid-template-columns:1fr}}
@media (max-width:900px){.layout{grid-template-columns:1fr}nav{display:none}.stats{grid-template-columns:repeat(2,1fr)}}
</style>
</head>
<body>
<div class="top"><a href="../{{HOME}}">← {{HOME_T}}</a><span class="lang">{{SWITCH}}</span></div>
<header class="hero">
  <div>
    <div class="tag">AIPLANT · ON-DEMAND MAKING · WORKFLOW<em>REV {{REV}}</em></div>
    <h1>{{TITLE}}</h1>
    <div class="intro">{{INTRO}}</div>
    <div class="stats">{{STATS}}</div>
  </div>
  <div class="cover"><img src="img/site/hero.jpg" alt="{{COVER_ALT}}"><span>{{COVER_CAP}}</span></div>
</header>
<div class="pipe">
  <div class="pipe-head"><h2>// PIPELINE</h2>
    <div class="legend">
      <button data-f="all" class="on"><i style="background:#fff"></i>{{F_ALL}}</button>
      <button data-f="human"><i style="background:var(--mag)"></i>{{F_HUMAN}}</button>
      <button data-f="ai"><i style="background:var(--cyan)"></i>{{F_AI}}</button>
      <button data-f="both"><i style="background:var(--amber)"></i>{{F_BOTH}}</button>
    </div>
    <span class="pipe-tip">{{PIPE_TIP}}</span></div>
  <div class="pipeline">{{PIPELINE}}</div>
</div>
<div class="layout">
  <nav>{{NAV}}</nav>
  <main>
{{MAIN}}
  </main>
</div>
<footer>{{FOOT}}</footer>
<div class="lightbox"><img alt=""><div></div></div>
<script>
// 数字滚动
const io0=new IntersectionObserver(es=>es.forEach(e=>{if(!e.isIntersecting)return;const b=e.target,n=+b.dataset.n;let t=0;
  const tick=()=>{t+=1/40;b.textContent=Math.round(n*Math.min(1,1-Math.pow(1-t,3)));if(t<1)requestAnimationFrame(tick)};tick();io0.unobserve(b)}));
document.querySelectorAll('.stat b').forEach(b=>io0.observe(b));
// 左侧目录高亮
const links=[...document.querySelectorAll('nav a')];
const io2=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting)links.forEach(a=>a.classList.toggle('on',a.getAttribute('href')==='#'+e.target.id))}),{rootMargin:'-20% 0px -70% 0px'});
document.querySelectorAll('section[id],article[id]').forEach(el=>io2.observe(el));
// 按负责人筛选
document.querySelectorAll('.legend button').forEach(btn=>btn.onclick=()=>{
  const f=btn.dataset.f;document.querySelectorAll('.legend button').forEach(b=>b.classList.toggle('on',b===btn));
  document.querySelectorAll('.node').forEach(n=>n.classList.toggle('dim',f!=='all'&&n.dataset.owner!==f));
  document.querySelectorAll('.step').forEach(s=>s.classList.toggle('hide',f!=='all'&&!s.classList.contains(f)));
});
// 点图片放大
const lb=document.querySelector('.lightbox');
document.querySelectorAll('figure').forEach(f=>f.onclick=()=>{lb.querySelector('img').src=f.querySelector('img').src;
  lb.querySelector('div').textContent=f.querySelector('figcaption').textContent;lb.classList.add('on')});
lb.onclick=()=>lb.classList.remove('on');
document.addEventListener('keydown',e=>{if(e.key==='Escape')lb.classList.remove('on')});
</script>
</body>
</html>
"""


def outputs() -> dict[Path, str]:
    files = {IMG / name: fn() for name, fn in DIAGRAMS.items()}
    files |= {IMG / "en" / name: svg_en(fn()) for name, fn in DIAGRAMS.items()}
    files[OUT] = build()
    files[OUT_EN] = build("en")
    return files


def shape(md: str) -> list[str]:
    """文档骨架：标题级别、表格行数和列数、图片。中英文应该一样。"""
    out = []
    for kind, data in parse_blocks(md.splitlines()):
        if kind == "table":
            out.append(f"表格 {len(data)} 行 {len(data[0])} 列")
        elif kind == "figs":
            out.append("图 " + "、".join(src.replace("img/workflow/en/", "img/workflow/") for _, src in data))
        elif kind == "list":
            out.append(f"列表 {len(data)} 条")
        elif kind != "p" and kind != "quote":
            out.append(kind)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    zh, en = SRC.read_text(encoding="utf-8"), SRC_EN.read_text(encoding="utf-8")
    digest = hashlib.sha256(zh.encode()).hexdigest()
    a, b = shape(zh), shape(en)
    if a != b:
        k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        print(f"❌ 中英文结构对不上，第 {k + 1} 块：中文 {a[k:k + 1]}，英文 {b[k:k + 1]}（改 docs/workflow.en.md）")
        return 1
    files = outputs()
    missing = [src for src in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", zh + en)
               if not (DOCS / src).exists() and (DOCS / src) not in files]
    if missing:
        print("❌ workflow.md 引用的图片不存在：" + "、".join(missing))
        return 1
    if "--synced" in sys.argv:
        SYNCED.parent.mkdir(parents=True, exist_ok=True)
        SYNCED.write_text(digest + "\n", encoding="utf-8", newline="\n")
    if not SYNCED.exists() or SYNCED.read_text(encoding="utf-8").strip() != digest:
        print("⚠️ workflow.md 改过，英文版可能要跟着改；改好后运行 python tools/workflow_page.py --synced")
    if "--check" in sys.argv:
        stale = [p for p, s in files.items() if not p.exists() or p.read_text(encoding="utf-8") != s]
        if stale:
            print("❌ 不是最新的：" + "、".join(str(p.relative_to(ROOT)) for p in stale) + "（运行 python tools/workflow_page.py）")
            return 1
        print("✅ 中英文流程页和示意图都是最新的")
        return 0
    for p, s in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(s, encoding="utf-8", newline="\n")
    print(f"已生成 {OUT.name}（{len(files[OUT]) // 1024} KB）、{OUT_EN.name}（{len(files[OUT_EN]) // 1024} KB）和 {len(DIAGRAMS) * 2} 张示意图")
    return 0


if __name__ == "__main__":
    sys.exit(main())
