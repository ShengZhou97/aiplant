"""生成网站首页：index.html（中文）和 index.en.html（英文）。GitHub Pages 从仓库根目录发布。

用法：python tools/site_page.py [--check]
  --check  只检查首页是不是最新的、链接和图片在不在、中英文有没有漏，不写文件

改文字就改下面的 T，再跑一次。11 步的名字和状态从 docs/workflow.md / workflow.en.md 读，不在这里重复写。
“现在做到哪”照 docs/build/build-log.md 写，更新时把 AS_OF 一起改。
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

import workflow_page as wp

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/ShengZhou97/aiplant"
SITE = "https://shengzhou97.github.io/aiplant/"
AS_OF = "2026-12-25"

# 每一段都是 (中文, 英文)
T = {
    "title": ("按需造物：和 AI 一起做小设备，以桌面番茄箱为例",
             "On-demand making: building a device with AI, with a desktop tomato box as the example"),
    "desc": ("一套人和 AI 合作做硬件的流程，用一台真实的桌面番茄种植箱从头走一遍。全过程公开。",
             "A process for people and AI to build hardware together, shown on one real example: a desktop tomato box. Everything is public."),
    "logo": ("按需造物", "On-demand making"),
    "nav_flow": ("流程", "Process"), "nav_look": ("看模型", "Models"), "nav_now": ("进度", "Progress"),
    "h1": ("和 AI 一起做小设备，<br>以桌面番茄箱为例",
             "Building a device with AI.<br>The example: a tomato box."),
    "lead": ("按需造物是一套人和 AI 合作做硬件的流程：人在电脑上提需求、拍板，再动手做；AI 查资料、画电路板、写固件、出装配图。图里的番茄箱 aiplant 是用它做的第一个例子，功能是照顾番茄。",
             "On-demand making is a process for building hardware with AI. A person describes the need at a computer, makes the decisions and does the building. AI does the research, circuit board, firmware and assembly drawings. The box in the picture, aiplant, is the first example. Its own job is to look after a tomato."),
    "cta1": ("看番茄箱是怎么做出来的",
             "See how the box was made"), "cta2": ("转动番茄箱 3D 模型",
             "Turn the box in 3D"),
    "tag": ("例子：桌面番茄箱", "The example: a tomato box"),
    "hero_alt": ("整机渲染图：透明种植箱、站在箱顶的小鸟摄像头、旁边的番茄巴士控制盒", "Rendering: a clear plant box, a bird camera on top and a tomato-bus control box beside it"),
    "hero_cap": ("图按真实设计尺寸渲染，番茄植株是示意",
             "Rendered from the real design data; the plant is an illustration"),
    "flow_h": ("做这台番茄箱，分 11 步",
             "The tomato box in 11 steps"),
    "flow_p": ("每一步只有一个负责方：粉色是人，蓝色是 AI，黄色是一起做。带勾的已经完成，闪动的正在做。点一步看它的产出、关口和踩过的坑。",
             "Every step has one owner: pink is the human, blue is AI, and yellow is shared. A tick means done, a pulse means in progress. Click a step for its output, its gate and what went wrong."),
    "parts_h": ("这台番茄箱里外有什么",
             "What is in the tomato box"),
    "bus_h": ("番茄巴士", "The tomato bus"),
    "bus_p": ("停在箱子旁边的控制盒。电路板、12 V 电源、水泵和气泵都在车里，屏幕是它的脸：缺水、过热时表情会变。",
              "The control box parked beside the plant. It carries the circuit board, the 12 V supply, the water pump and the air pump. The screen is its face, and the expression changes when water runs low or it gets too hot."),
    "bird_h": ("小鸟", "The bird"),
    "bird_p": ("站在箱顶看着番茄，摄像头在胸口，背上的番茄花是喇叭孔。用手机打开网页就能看到它拍的画面。",
               "It sits on top and watches the tomato. The camera is in its chest and the tomato flower on its back is the speaker grille. Open a web page on your phone to see what it sees."),
    "pcb_h": ("控制板", "The control board"),
    "pcb_p": ("AI 画的 150×100 mm 两层板，嘉立创打样，人手工焊接。蠕动泵的停泵信号先过一道硬件浮球，程序出错也不会一直加水。",
              "A 150×100 mm two-layer board drawn by AI, made by JLCPCB and soldered by hand. The pump signal passes through a hardware float switch first, so a software bug cannot keep adding water."),
    "look_h": ("点开看看", "Take a closer look"),
    "l_flow": ("完整流程", "The full process"), "l_flow_p": ("每一步的产出、检查，还有真实踩过的坑", "Outputs, checks and real mistakes, step by step"),
    "l_box": ("整机 3D", "The whole machine in 3D"), "l_box_p": ("转动、点零件看设计理由，还能一步步看装配动画", "Rotate it, click a part for its reason, play the assembly"),
    "l_bird": ("小鸟 3D", "The bird in 3D"), "l_bird_p": ("外壳变透明，或者把它拆开", "Fade the shell or pull it apart"),
    "l_log": ("实验记录", "Test records"), "l_log_p": ("每个传感器怎么测、测出什么、改了什么", "How each sensor was tested, what we saw and what changed"),
    "l_solder": ("焊接助手", "Soldering guide"), "l_solder_p": ("按顺序点亮每个要焊的元件", "Lights up each component in soldering order"),
    "l_wire": ("接线助手", "Wiring guide"), "l_wire_p": ("每根线接哪里、插头怎么压", "Where every wire goes and how to crimp it"),
    "zh_only": ("", "in Chinese"),
    "now_h": ("番茄箱做到哪了",
             "Where the tomato box stands"),
    "now_p": (f"截至 {AS_OF}，第 9 步“搭建”正在进行，还没有整机连续运行过。", f"As of {AS_OF}, step 9 (build) is under way. The complete machine has not run continuously yet."),
    "done_h": ("已经在桌上测过", "Tested on the bench"), "todo_h": ("还没完成", "Not done yet"),
    "log_a": ("看搭建记录", "Read the build log"),
    "foot": ("代码、电路、3D 文件和全部记录都在 GitHub", "Code, circuits, 3D files and all records are on GitHub"),
}
DONE = [
    ("控制板焊好并上电，真板自检 207 项全过", "Control board soldered and powered; all 207 self-test checks passed on the real board"),
    ("温湿度、空气质量、水温、CO₂、水位、漏水、触摸逐个测过", "Temperature, humidity, air quality, water temperature, CO₂, water level, leak and touch sensors tested one by one"),
    ("水泵能补水（约 200 mL/min）、能排水；抬起高位浮球会停泵", "The pump fills (about 200 mL/min) and drains, and lifting the high-level float stops it"),
    ("植物灯亮 10 分钟以上，只是温的", "The grow light ran for over 10 minutes and only got warm"),
    ("小鸟连上 Wi-Fi，手机能看到画面，喇叭和麦克风能用", "The bird is on Wi-Fi: live picture on a phone, speaker and microphone working"),
]
TODO = [
    ("加热垫通电会变暖，过热断电保护还没带电测过", "The heating pad warms up, but its over-temperature cut-off has not been tested under power"),
    ("暖风机单独测过发热，装进箱子后还没通电测温度", "The air heater was tested on its own, but not yet powered inside the box"),
    ("把所有零件装进箱子，整机连续运行", "Mount everything in the box and run the complete machine"),
    ("种出番茄，再拿真实数据和设计对比", "Grow a tomato, then compare real data with the design"),
]
# (键, 图片, 中文链接, 英文链接, 英文界面要不要标“中文内容”)
LOOK = [
    ("l_flow", "docs/img/site/flow.jpg", "docs/workflow.html", "docs/workflow.en.html", False),
    ("l_box", "docs/img/site/box3d.jpg", "cad/out/layout.html", None, True),
    ("l_bird", "docs/img/site/bird3d.jpg", "docs/bird_view.html", None, True),
    ("l_log", "docs/img/site/log.jpg", "measure/index.html", None, True),
    ("l_solder", "docs/img/site/solder.jpg", "docs/build/solder-guide.html", None, True),
    ("l_wire", "docs/img/site/wiring.jpg", "docs/build/wiring-guide.html", None, True),
]
PARTS = [("bus", "docs/bus_front.png"), ("bird", "docs/bird_face.png"), ("pcb", "docs/pcb_3d_top.png")]
FILES = ("index.html", "index.en.html")

CSS = """
:root{--bg:#0a1834;--bg2:#10285a;--panel:#11284f;--line:rgba(140,185,255,.2);--cyan:#3fd0ff;--mag:#ff6fcf;--amber:#ffc04d;--lime:#7ee787;
--tomato:#ff6b4a;--txt:#dde8f7;--dim:#a3b7d4;--sans:"HarmonyOS Sans SC","Noto Sans SC","Microsoft YaHei UI","Microsoft YaHei","PingFang SC","Segoe UI",sans-serif;
--num:Bahnschrift,"DIN Alternate","Segoe UI",sans-serif}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--txt);font:17px/1.75 var(--sans);-webkit-font-smoothing:antialiased}
a{color:var(--cyan);text-decoration:none}a:hover{text-decoration:underline}
:focus-visible{outline:2px solid var(--cyan);outline-offset:3px;border-radius:4px}
.w{max-width:1240px;margin:0 auto;padding:0 32px}
.bar{position:relative;z-index:3;display:flex;align-items:center;gap:26px;padding-top:22px;font-size:15px}
.bar .logo{font-weight:800;font-size:22px;color:#fff;margin-right:12px}
.bar a{color:var(--txt)}.lang{white-space:nowrap;flex:none;display:flex;margin-left:auto;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.lang a,.lang b{padding:3px 13px;font-weight:400}.lang b{background:var(--txt);color:#0a1834}
.hero{position:relative;overflow:hidden;background:linear-gradient(180deg,#132f66,var(--bg))}
.hero .w.in{position:relative;z-index:2;min-height:660px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;padding-bottom:70px}
.shot{position:absolute;z-index:1;right:max(-60px,calc(50vw - 700px));top:34px;height:calc(100% - 34px);aspect-ratio:1}
.shot img{-webkit-mask:radial-gradient(ellipse 52% 64% at 47% 47%,#000 60%,rgba(0,0,0,.6) 80%,transparent 100%);mask:radial-gradient(ellipse 52% 64% at 47% 47%,#000 60%,rgba(0,0,0,.6) 80%,transparent 100%)}
.shot img{width:100%;height:100%;object-fit:cover;display:block}
.shot span{position:absolute;left:52%;transform:translateX(-50%);bottom:1.5%;white-space:nowrap;font-size:15px;font-weight:700;color:#0a1834;background:var(--txt);padding:3px 14px;border-radius:7px}
h1{font-size:clamp(36px,4.7vw,64px);line-height:1.18;font-weight:800;color:#fff;margin:0 0 22px;letter-spacing:-.01em;text-wrap:balance}
.lead{max-width:31em;margin:0 0 32px;font-size:18px}
.cta{display:flex;gap:14px;flex-wrap:wrap}.cta a{padding:11px 22px;border-radius:9px;font-weight:700;font-size:16px;border:1px solid var(--line);color:#fff;background:rgba(10,24,52,.55)}
.cta a:first-child{background:var(--tomato);border-color:var(--tomato);color:#2a0b03}.cta a:hover{text-decoration:none;filter:brightness(1.12)}
.cap{margin:26px 0 0;font-size:13px;color:var(--dim)}
section{padding:84px 0 0}h2{font-size:clamp(26px,2.7vw,36px);line-height:1.3;color:#fff;margin:0 0 10px;font-weight:800;text-wrap:balance}
.sub{color:var(--dim);max-width:44em;margin:0 0 26px}
.pl{position:relative;display:grid;grid-template-columns:repeat(11,minmax(92px,1fr));gap:4px;overflow-x:auto;padding:14px 0 20px}
.pl:before{content:"";position:absolute;left:46px;width:calc(100% - 92px);top:47px;height:2px;background:linear-gradient(90deg,var(--mag),var(--cyan));opacity:.45}
.pl:after{content:"";position:absolute;top:43px;left:46px;width:90px;height:10px;border-radius:9px;background:radial-gradient(closest-side,#fff,var(--cyan),transparent);animation:go 6s linear infinite}
@keyframes go{to{left:calc(100% - 136px)}}
.st{position:relative;z-index:1;text-align:center;color:var(--txt);font-size:14px;line-height:1.4;--c:var(--cyan)}.st.human{--c:var(--mag)}.st.both{--c:var(--amber)}
.st:hover{text-decoration:none}.st:hover .r{background:#1a3b72}
.r{position:relative;width:66px;height:66px;margin:0 auto 10px;border-radius:50%;border:2px solid var(--c);background:#0d2047;display:flex;flex-direction:column;align-items:center;justify-content:center;color:var(--c)}
.r svg{width:23px;height:23px}.r span{font:600 13px/1 var(--num);color:#fff;margin-top:3px}
.st.ok .r:after{content:"✓";position:absolute;right:-5px;top:-4px;width:21px;height:21px;border-radius:50%;background:var(--lime);color:#06231a;font:700 13px/21px var(--sans)}
.st.wip .r{animation:pu 1.8s infinite}.st.todo .r{border-style:dashed;opacity:.6}
@keyframes pu{50%{box-shadow:0 0 0 7px color-mix(in srgb,var(--c) 26%,transparent)}}
.st small{display:block;color:var(--c);font-size:12.5px}
.parts{display:grid;grid-template-columns:1.25fr 1fr;grid-template-rows:auto auto;gap:22px;margin-top:26px}
.part{display:grid;border-radius:16px;overflow:hidden;background:var(--panel);align-content:start}.part img{display:block;width:100%;height:270px;object-fit:cover}
.part.bus{grid-row:span 2;grid-template-rows:1fr auto}.part.bus img{height:100%;min-height:430px;object-position:46% 50%;background:#f4ede0}
.part.pcb img{object-fit:contain;background:#000;padding:0}.part.bird img{object-fit:contain;background:#f4ede1}.part div{padding:20px 24px 24px}
h3{font-size:21px;color:#fff;margin:0 0 6px;line-height:1.35}.part p{margin:0;font-size:16px}
.look{display:grid;grid-template-columns:repeat(3,1fr);gap:22px;margin-top:26px}
.look a{color:var(--txt);border-radius:14px;overflow:hidden;background:var(--panel);transition:transform .2s}.look a:hover{text-decoration:none;transform:translateY(-4px)}
.look img{display:block;width:100%;aspect-ratio:16/10;object-fit:cover;object-position:top}.look div{padding:14px 18px 18px}.look h3{font-size:18px;margin:0 0 2px}
.look p{margin:0;font-size:15px;color:var(--dim)}.look em{font-style:normal;font-size:13px;font-weight:400;color:var(--amber);margin-left:8px}
.now{display:grid;grid-template-columns:1.2fr 1fr;gap:48px;margin-top:8px}.now ul{list-style:none;margin:0;padding:0}
.now li{position:relative;padding:11px 0 11px 34px;border-top:1px solid var(--line);font-size:16px;line-height:1.6}
.now li:before{position:absolute;left:4px;content:"✓";color:var(--lime);font-weight:700}.now .todo li:before{content:"";top:19px;width:12px;height:12px;border:2px solid var(--dim);border-radius:50%}
.more{margin:28px 0 0}
footer{margin-top:90px;border-top:1px solid var(--line);padding:26px 0 46px;color:var(--dim);font-size:15px}
@media(min-width:981px) and (max-width:1250px){.lead{max-width:44vw}}
@media(max-width:980px){.shot{position:relative;right:auto;height:auto;width:100%;max-width:560px;margin:0 auto 30px}.bar{width:100%}.hero{display:flex;flex-direction:column}
.hero .w.in{order:2;min-height:0;padding-bottom:20px;width:100%}.parts,.now{grid-template-columns:1fr}.part.bus{grid-row:auto}.part.bus img{min-height:0;height:300px}.look{grid-template-columns:1fr 1fr}
.pl{grid-template-columns:repeat(11,96px)}.pl:before{width:1000px}.pl:after{animation:none;display:none}}
html[lang=en] h1{font-size:clamp(33px,3.3vw,48px)}
@media(max-width:620px){body{font-size:16px}h1,html[lang=en] h1{font-size:33px}.bar .logo{font-size:18px;white-space:nowrap}.w{padding:0 20px}.bar{gap:16px}.bar .n{display:none}.look{grid-template-columns:1fr}section{padding-top:60px}.lead{font-size:17px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}html{scroll-behavior:auto}}
"""


def steps(lang: int) -> str:
    src = (wp.SRC, wp.SRC_EN)[lang]
    rows = next(d for k, d in wp.parse_blocks(src.read_text(encoding="utf-8").splitlines()) if k == "table" and d[0][0] == "#")
    page = ("docs/workflow.html", "docs/workflow.en.html")[lang]
    out = []
    for r in rows[1:]:
        n = int(r[0])
        state = "ok" if "✅" in r[5] else "wip" if "🟡" in r[5] else "todo"
        name = re.sub(r"[（(].*", "", r[1])
        owner = re.split(r"[（(]", r[2].replace("*", ""))[0].strip()
        out.append(f'<a class="st {wp.owner_class(r[2])} {state}" href="{page}#step-{n}"><div class="r">{wp.icon(wp.STEP_ICON[n - 1])}'
                   f'<span>{n:02d}</span></div>{html.escape(name)}<small>{html.escape(owner)}</small></a>')
    return "".join(out)


def build(lang: int) -> str:
    t = {k: v[lang] for k, v in T.items()}
    other = '<b>中文</b><a href="index.en.html" lang="en">English</a>' if lang == 0 else '<a href="index.html" lang="zh-CN">中文</a><b>English</b>'
    flow = LOOK[0][2 + lang]
    parts = "".join(f'<div class="part {k}"><img src="{img}" alt="" loading="lazy"><div><h3>{t[k + "_h"]}</h3><p>{t[k + "_p"]}</p></div></div>' for k, img in PARTS)
    look = "".join(
        f'<a href="{(en or zh) if lang else zh}"><img src="{img.replace("flow", "flow_en") if lang else img}" alt="" loading="lazy"><div><h3>{t[k]}'
        f'{"<em>" + t["zh_only"] + "</em>" if lang and only_zh else ""}</h3><p>{t[k + "_p"]}</p></div></a>'
        for k, img, zh, en, only_zh in LOOK)
    li = lambda items: "".join(f"<li>{x[lang]}</li>" for x in items)
    return f"""<!DOCTYPE html>
<html lang="{('zh-CN', 'en')[lang]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t['title']}</title>
<meta name="description" content="{t['desc']}">
<meta property="og:title" content="{t['title']}"><meta property="og:description" content="{t['desc']}">
<meta property="og:type" content="website"><meta property="og:url" content="{SITE}{'' if lang == 0 else FILES[1]}"><meta property="og:image" content="{SITE}docs/img/site/hero.jpg">
<link rel="alternate" hreflang="zh-CN" href="{SITE}"><link rel="alternate" hreflang="en" href="{SITE}{FILES[1]}">
<!-- 由 tools/site_page.py 生成，不要手改 -->
<style>{CSS}</style>
</head>
<body>
<div class="hero">
<div class="w bar"><span class="logo">{t['logo']}</span><a class="n" href="{flow}">{t['nav_flow']}</a><a class="n" href="#look">{t['nav_look']}</a><a class="n" href="#now">{t['nav_now']}</a><a class="n" href="{REPO}">GitHub</a><span class="lang">{other}</span></div>
<div class="shot"><img src="docs/img/site/hero.jpg" alt="{t['hero_alt']}"><span>{t['tag']}</span></div>
<div class="w in"><h1>{t['h1']}</h1><p class="lead">{t['lead']}</p>
<div class="cta"><a href="{flow}">{t['cta1']}</a><a href="cad/out/layout.html">{t['cta2']}</a></div><p class="cap">{t['hero_cap']}</p></div>
</div>
<main class="w">
<section><h2>{t['flow_h']}</h2><p class="sub">{t['flow_p']}</p><div class="pl">{steps(lang)}</div></section>
<section><h2>{t['parts_h']}</h2><div class="parts">{parts}</div></section>
<section id="look"><h2>{t['look_h']}</h2><div class="look">{look}</div></section>
<section id="now"><h2>{t['now_h']}</h2><p class="sub">{t['now_p']}</p>
<div class="now"><div><h3>{t['done_h']}</h3><ul>{li(DONE)}</ul></div><div class="todo"><h3>{t['todo_h']}</h3><ul>{li(TODO)}</ul></div></div>
<p class="more"><a href="{REPO}/blob/main/docs/build/build-log.md">{t['log_a']}{' (' + t['zh_only'] + ')' if lang else ''}</a></p></section>
</main>
<footer><div class="w">{t['foot']}{'：' if lang == 0 else ': '}<a href="{REPO}">ShengZhou97/aiplant</a></div></footer>
</body>
</html>
"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    pages = {ROOT / f: build(i) for i, f in enumerate(FILES)}
    problems = []
    for p, s in pages.items():
        for link in re.findall(r'(?:src|href)="([^"#:]+)(?:#[^"]*)?"', s):
            if not (ROOT / link).exists() and link not in FILES:
                problems.append(f"{p.name} 里的 {link} 不存在")
    text = re.sub(r"<!--.*?-->|<style>.*?</style>", "", pages[ROOT / FILES[1]], flags=re.S).replace(">中文<", "")
    if left := re.findall(r"[\u4e00-\u9fff]+", text):
        problems.append("英文首页里还有中文：" + "、".join(left[:5]))
    if "--check" in sys.argv:
        problems += [f"{p.name} 不是最新的（运行 python tools/site_page.py）" for p, s in pages.items() if not p.exists() or p.read_text(encoding="utf-8") != s]
    if problems:
        print("❌ " + "；".join(problems))
        return 1
    if "--check" in sys.argv:
        print("✅ 中英文首页是最新的，链接和图片都在")
        return 0
    for p, s in pages.items():
        p.write_text(s, encoding="utf-8", newline="\n")
    print("已生成 " + "、".join(FILES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
