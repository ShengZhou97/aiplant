"""焊接助手：把下单的 Gerber 包（里面的飞针测试文件有每个元件的位置、每个焊盘接哪个网络）做成一个网页，
按 docs/step9-build.md 第 5 节的 E1–E6 分段，一个一个元件在板子图上点亮、放大，告诉你焊哪、什么值、哪头朝哪。

为什么要它（2026-12-20 人）：板子上没印位号（C1、R3……），对着 BOM 找位置太难。
数据来源：hardware/eda/control/results/aiplant-control-gerber.zip（2026-12-17 下单的那份）里的
  FlyingProbeTesting.json（元件中心、角度、每个焊盘的坐标 / 网络 / 形状）+ 丝印 / 阻焊 / 外框 Gerber（画背景）
  hardware/eda/control/results/bom.csv（值、封装、立创编号）
运行：.venv/Scripts/python.exe -X utf8 hardware/eda/control/solder_guide.py → docs/build/solder-guide.html（双击用浏览器打开）
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from pcb_view import drills, parse  # noqa: E402

ZIP = HERE / "results/aiplant-control-gerber.zip"
BOM = HERE / "results/bom.csv"
OUT = ROOT / "docs/build/solder-guide.html"
MIL = 0.0254

# 分段：和 docs/step9-build.md 第 5 节一致。段内按“矮的、细脚的先焊，高的、大的后焊”排
STAGES = [
    ("E1", "12V 输入", "J1 螺丝端子、TVS、两个 12V 大电容",
     "D1 C1 C2 J1",
     "焊完量 12V–地不短路（万用表蜂鸣档不响）；接 12V **限流**（可调电源限 0.3A），电流应几乎为 0。"),
    ("E2", "5V 降压", "LM2596 降压芯片、电感、续流二极管、输入 / 输出电容",
     "C4 C7 D2 U1 L1 C3 C5 C6",
     "量 5V–地不短路；接 12V 限流，5V 测点约 5.0V，电流很小。U1 背面大焊盘要焊满（散热）。"),
    ("E3", "小 MOSFET 通道", "灯、两个风扇、气泵、振动马达、蜂鸣器 6 路 + 风扇测速保护",
     "R13 R14 R15 R16 R18 R19 R21 R22 R23 R24 R25 R26 R17 R20 Q2 Q3 Q4 Q5 Q6 Q7 D3 D4 D5 D6",
     "不通电量：每个 MOS 的栅极（G）到地约 10kΩ；12V–地、5V–地仍不短路。"),
    ("E4", "大功率通道", "栅极驱动 UCC27517 ×3 + AOD4184A ×3（蠕动泵、PTC、加热垫）",
     "U3 U4 U5 C12 C13 C14 C15 C16 C17 R27 R28 R29 R30 R31 R32 R33 R34 R35 R36 R37 R38 D7 Q8 Q9 Q10",
     "量 12V–地不短路；接 12V 限流，三个驱动芯片不发热。Q8–Q10 背面大焊盘要焊满。"),
    ("E5", "逻辑和插座", "PCF8574、上拉电阻、漏水供电开关、所有插座、两条排母",
     "U2 R1 R2 R3 R4 R5 R6 R7 R8 R9 R10 R11 R12 C8 C9 C10 C11 Q1 "
     "J2 J3 J4 J7 J8 J9 J10 J11 J12 J13 J14 J15 J17 J18 J20 J21 J22 J16 J19 J23 J24 J25 J5 J6",
     "先只插 USB（不接 12V），插上 ESP32；烧录自检固件，I²C 扫描能看到 PCF8574（地址 0x20–0x27）。"),
    ("E6", "接 12V 联调", "不焊东西：ESP32 插着，接 12V 限流",
     "",
     "自检固件逐路开关，每路负载口电压对；没问题再把限流换成正常保险丝。"),
]


def kind(ref: str, fp: str) -> tuple[str, str]:
    """(种类, 方向说明)"""
    if ref.startswith("R"):
        return "电阻 0805", "没有方向，两头随便。"
    if ref.startswith("C") and "BD6.3" in fp:
        return "电解电容（铝壳）", "**有方向**：铝壳顶上的黑色半圆 / 底座斜角 = 负极，朝“−”那头（接 GND，下图里没有黄圈的焊盘）；板上白色“+”那头接正极（黄圈 1 号焊盘）。"
    if ref.startswith("C"):
        return "贴片电容 0805", "没有方向，两头随便。"
    if ref.startswith("D"):
        return "二极管", "**有方向**：管子上的白 / 灰竖杠（负极）对着黄圈的 1 号焊盘；板上二极管符号那根竖线也在这头。"
    if ref.startswith("L"):
        return "功率电感", "没有方向。焊盘大，烙铁调高（380°C 左右）、多停一会儿。"
    if ref.startswith("U1"):
        return "TO-263 降压芯片", "只有一种放法：5 个小脚一排，背面大散热片压在大焊盘上。先焊一个小脚定位，再焊大焊盘（热风枪最好；烙铁用大刀头 + 多点助焊剂）。"
    if ref.startswith("U2"):
        return "SOIC-16 芯片", "**有方向**：芯片上的小圆点 / 缺口对着黄圈的 1 号脚。先焊对角两个脚定位，看齐了再拖焊其余脚，连锡用吸锡带吸掉。"
    if ref.startswith("U"):
        return "SOT-23-5 芯片", "一边 3 个脚、一边 2 个脚，只有一种放得上去；小圆点对黄圈 1 号脚。"
    if ref in ("Q8", "Q9", "Q10"):
        return "TO-252 大 MOS", "只有一种放法：两个小脚朝外，背面散热片压在大焊盘上。先焊一个小脚定位，再把大焊盘焊满。"
    if ref.startswith("Q"):
        return "SOT-23 小 MOS", "3 个脚，一边 1 个、一边 2 个，只有一种放得上去。"
    if ref in ("J5", "J6"):
        return "2.54 排母 1×22", "没有方向。**两条都先插在 ESP32 开发板的针上，再一起放上板子焊**，这样两条排母一定平行、间距对。"
    if "KF301" in fp:
        return "螺丝端子 5.0", "接线口朝板子外边（朝白框开口那边），压平再焊。"
    return "XH 插座", "塑料壳按板上白框摆（白框画小方块的那一边对壳子上有两个小方槽的那一边）。黄圈 = 1 号脚。以后接设备的线时，先插上插头，按下图每个焊盘写的名字认线，不按线色。"


def load():
    z = zipfile.ZipFile(ZIP)
    names = z.namelist()
    fp = json.loads(z.read(next(n for n in names if n.startswith("FlyingProbe"))).decode("utf-8"))
    g = {n: z.read(n).decode("utf-8", errors="replace") for n in names if not n.endswith((".json", ".txt"))}
    return fp, g


def components(fp) -> dict:
    """飞针文件 → {位号: 中心、角度、焊盘（坐标 mm、网络、形状）}"""
    comps = {r[1]: dict(x=r[3] * MIL, y=r[4] * MIL, a=r[5], pins=[]) for r in fp["components"]["rows"]}
    for r in fp["pins"]["rows"]:
        ref, pin = r[1].rsplit("_", 1)
        comps[ref]["pins"].append(dict(n=pin, x=round(r[2] * MIL, 3), y=round(r[3] * MIL, 3), th=r[5] != "SMD", net=r[6],
                                       sh=r[8], w=round(r[9] * MIL, 3), h=round(r[10] * MIL, 3), ang=r[13]))
    return comps


def board_bg(g, comps) -> list[str]:
    """整板背景 SVG：顶层铜、外框、焊盘、丝印、钻孔（y 取反，单位 mm）"""
    layers = [("TopLayer.GTL", "#c8553f", 0.22), ("BoardOutlineLayer.GKO", "#f0e000", 1.0)]
    bg = []
    for frag, col, op in layers:
        n = next(n for n in g if n.endswith(frag))
        bg += parse(g[n], col, op)
    for c in comps.values():                      # 焊盘（露铜，金色）：按飞针文件画，阻焊层的异形光圈 pcb_view 读不了
        for q in c["pins"]:
            if q["sh"] == "R":
                bg.append(f'<rect x="{q["x"] - q["w"] / 2:.3f}" y="{-q["y"] - q["h"] / 2:.3f}" width="{q["w"]:.3f}" height="{q["h"]:.3f}" '
                          f'transform="rotate({-q["ang"]} {q["x"]:.3f} {-q["y"]:.3f})" fill="#d8b04a"/>')
            else:
                bg.append(f'<ellipse cx="{q["x"]:.3f}" cy="{-q["y"]:.3f}" rx="{q["w"] / 2:.3f}" ry="{q["h"] / 2:.3f}" '
                          f'transform="rotate({-q["ang"]} {q["x"]:.3f} {-q["y"]:.3f})" fill="#d8b04a"/>')
    n = next(n for n in g if n.endswith("TopSilkscreenLayer.GTO"))
    bg += parse(g[n], "#ffffff", 0.95)
    for n, t in g.items():
        if n.startswith("Drill_"):
            bg += drills(t)
    return bg


def main() -> None:
    fp, g = load()
    comps = components(fp)
    # 坐标和 Gerber 对得上吗：每个插件焊盘都要落在一个钻孔上
    holes = []
    for n, t in g.items():
        if n.startswith("Drill_PTH_Through.") or n.startswith("Drill_PTH_Through_"):
            holes += [(float(a), float(b)) for a, b in re.findall(r"X(-?[\d.]+)Y(-?[\d.]+)", t)]
    bad = [(ref, p["n"]) for ref, c in comps.items() for p in c["pins"] if p["th"]
           and min((p["x"] - hx) ** 2 + (p["y"] - hy) ** 2 for hx, hy in holes) > 0.05 ** 2]
    if bad:
        sys.exit(f"❌ 飞针坐标和钻孔对不上：{bad[:5]}")
    bom = {}
    for row in csv.DictReader(io.StringIO(BOM.read_text(encoding="utf-8-sig")), delimiter="\t"):
        for ref in row["Designator"].split(","):
            bom[ref.strip()] = dict(val=row["Comment"], fp=row["Footprint"], lcsc=row["Supplier Part"])
    staged = [r for s in STAGES for r in s[3].split()]
    missing = sorted(set(comps) - set(staged), key=lambda r: (r[0], int(re.sub(r"\D", "", r))))
    dup = sorted({r for r in staged if staged.count(r) > 1})
    if missing or dup or set(staged) - set(comps):
        sys.exit(f"❌ 分段漏了 {missing}，重复 {dup}，多出 {sorted(set(staged) - set(comps))}")
    parts = {}
    for ref, c in comps.items():
        b = bom[ref]
        k, how = kind(ref, b["fp"])
        xs = [p["x"] for p in c["pins"]]
        ys = [p["y"] for p in c["pins"]]
        pad = max(max(p["w"], p["h"]) for p in c["pins"]) / 2 + 0.8
        parts[ref] = dict(ref=ref, val=b["val"], fp=b["fp"], lcsc=b["lcsc"], kind=k, how=how,
                          bb=[min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad], pins=c["pins"],
                          th=any(p["th"] for p in c["pins"]))
    bg = board_bg(g, comps)
    data = dict(stages=[dict(id=s[0], name=s[1], what=s[2], refs=s[3].split(), test=s[4]) for s in STAGES], parts=parts)
    html = TEMPLATE.replace("/*DATA*/", json.dumps(data, ensure_ascii=False)).replace("<!--BG-->", "\n".join(bg))
    OUT.write_text(html, encoding="utf-8")
    print(f"✅ {OUT.relative_to(ROOT)}：{len(parts)} 个元件分 {len(STAGES) - 1} 段，插件焊盘和钻孔全部对上")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh"><head><meta charset="utf-8"><title>控制板焊接助手</title>
<style>
body{margin:0;font-family:"Microsoft YaHei",sans-serif;display:flex;height:100vh;background:#111;color:#eee}
#side{width:380px;overflow:auto;padding:12px;box-sizing:border-box;background:#1b1b1b}
#main{flex:1;display:flex;flex-direction:column;min-width:0}
#top{display:flex;background:#222}#info{flex:1;padding:10px 14px;min-height:118px;font-size:15px;line-height:1.55}
#mini{width:260px;height:176px;flex:none;background:#0b2a17;border-left:1px solid #444;cursor:pointer}
#zoom{position:absolute;right:14px;bottom:14px;display:flex;gap:6px}#zoom button{font-size:18px;padding:4px 12px}
#main{position:relative}
#info b.ref{font-size:22px;color:#ffd24d;margin-right:8px}
svg{flex:1;width:100%;background:#0b2a17}
h2{font-size:16px;margin:14px 0 4px;cursor:pointer}
.stage{border-left:4px solid #555;padding-left:8px;margin-bottom:10px}
.stage.on{border-color:#ffd24d}
.test{font-size:12.5px;color:#9fd39f;margin:4px 0}
.what{font-size:12.5px;color:#aaa}
.p{display:flex;align-items:center;gap:6px;padding:2px 4px;cursor:pointer;font-size:14px;border-radius:4px}
.p:hover{background:#333}.p.sel{background:#5a4a10}.p.done span{color:#6c6;text-decoration:line-through}
.p small{color:#999}
button{background:#333;color:#eee;border:1px solid #555;padding:4px 10px;border-radius:4px;cursor:pointer}
.tip{font-size:12.5px;color:#bbb;background:#262626;padding:8px;border-radius:6px}
</style></head><body>
<div id="side">
 <div style="font-size:18px;font-weight:bold">控制板焊接助手</div>
 <div class="tip">点一个元件：右边放大到它的位置，<b style="color:#ffd24d">黄框</b> = 焊这里，<b style="color:#ffd24d">黄圈</b> = 1 号脚，
 每个焊盘写着它接的网络。焊好打勾（会记住）。<br>键盘：<b>→</b> 下一个、<b>←</b> 上一个、<b>空格</b> 打勾并跳到下一个、<b>Esc</b> 看整板、<b>－ / ＋</b> 缩小 / 放大（或鼠标滚轮）。右上角小图 = 整板，红框是当前元件。<br>
 板子方向：螺丝端子那一排在<b>下面</b>，和图一样摆在桌上。</div>
 <div id="stages"></div>
 <button onclick="if(confirm('清掉所有勾？'))localStorage.removeItem(KEY),render()">清掉所有勾</button>
</div>
<div id="main"><div id="top"><div id="info">先在左边点一段（E1 开始），或者按 → 从第一个元件开始。</div>
<svg id="mini" viewBox="-2 -102 154 104" preserveAspectRatio="xMidYMid meet" title="整板缩略图：红框 = 正在焊的元件；点一下看整板"><use href="#bg"/><g id="miniov"></g></svg></div>
<svg id="svg" viewBox="-2 -102 154 104" preserveAspectRatio="xMidYMid meet">
<g id="bg"><!--BG--></g><g id="ov"></g></svg>
<div id="zoom"><button onclick="zoomBy(1.5)" title="缩小（看大一点范围）">－</button><button onclick="zoomBy(1/1.5)" title="放大">＋</button><button onclick="whole()">整板</button></div></div>
<script>
const D=/*DATA*/;
const KEY='aiplant-solder-done';
const done=()=>JSON.parse(localStorage.getItem(KEY)||'{}');
const order=D.stages.flatMap(s=>s.refs);
let cur=null, stage=null, Z=2.5;
const NS='http://www.w3.org/2000/svg';
function el(t,a,p){const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);p&&p.appendChild(e);return e}
function stageOf(r){return D.stages.find(s=>s.refs.includes(r))}
function render(){
  const dn=done(), box=document.getElementById('stages'); box.innerHTML='';
  for(const s of D.stages){
    const n=s.refs.filter(r=>dn[r]).length;
    const d=document.createElement('div'); d.className='stage'+(stage===s.id?' on':'');
    d.innerHTML=`<h2>${s.id} ${s.name} <small style="color:#999">${n}/${s.refs.length}</small></h2><div class="what">${s.what}</div><div class="test">焊完这段：${s.test.replace(/\*\*(.+?)\*\*/g,'<b>$1</b>')}</div>`;
    d.querySelector('h2').onclick=()=>{stage=s.id;cur=null;render()};
    for(const r of s.refs){const p=D.parts[r];
      const q=document.createElement('div'); q.className='p'+(dn[r]?' done':'')+(cur===r?' sel':'');
      q.innerHTML=`<input type="checkbox" ${dn[r]?'checked':''}><span><b>${r}</b> ${p.val}</span><small>${p.kind}</small>`;
      q.querySelector('input').onclick=e=>{e.stopPropagation();toggle(r)};
      q.onclick=()=>select(r); d.appendChild(q)}
    box.appendChild(d)}
  draw()}
function toggle(r){const dn=done();dn[r]=!dn[r];localStorage.setItem(KEY,JSON.stringify(dn));render()}
function select(r){cur=r;stage=stageOf(r).id;render();
  const p=D.parts[r], s=stageOf(r);
  document.getElementById('info').innerHTML=`<b class="ref">${r}</b><b>${p.val}</b>　${p.kind}　<small style="color:#999">${p.fp}　立创 ${p.lcsc}</small><br>`+
   `方向：${p.how.replace(/\*\*(.+?)\*\*/g,'<b style="color:#ff8a65">$1</b>')}<br><small style="color:#9fd39f">属于 ${s.id} ${s.name}；`+
   `焊盘：${p.pins.filter((x,i,a)=>a.findIndex(y=>y.n===x.n)===i).map(x=>x.n+' = '+x.net).join('，')}</small>`;
  document.querySelector('.p.sel')?.scrollIntoView({block:'nearest'})}
function draw(){
  const ov=document.getElementById('ov'); ov.innerHTML=''; const dn=done(), svg=document.getElementById('svg');
  const st=stage&&D.stages.find(s=>s.id===stage);
  for(const r in D.parts){const p=D.parts[r],[x0,y0,x1,y1]=p.bb;
    const inSt=st&&st.refs.includes(r);
    const col=r===cur?'#ffd24d':dn[r]?'#4caf50':inSt?'#4fc3f7':null;
    if(!col)continue;
    el('rect',{x:x0,y:-y1,width:x1-x0,height:y1-y0,fill:r===cur?'rgba(255,210,77,.15)':'none',stroke:col,'stroke-width':r===cur?.5:.3,rx:.6},ov);
    const hit=el('rect',{x:x0,y:-y1,width:x1-x0,height:y1-y0,fill:'transparent',style:'cursor:pointer'},ov);hit.onclick=()=>select(r);
    if(r!==cur&&(inSt||dn[r]))el('text',{x:(x0+x1)/2,y:-(y0+y1)/2+1,'font-size':2.6,'text-anchor':'middle',fill:col,'font-weight':'bold',stroke:'#000','stroke-width':.25,'paint-order':'stroke'},ov).textContent=r}
  if(cur){const p=D.parts[cur],[x0,y0,x1,y1]=p.bb,cx=(x0+x1)/2,cy=(y0+y1)/2,w=Math.min(160,(Math.max(x1-x0,y1-y0)+12)*Z),h=w*0.66;
    svg.setAttribute('viewBox',`${cx-w/2} ${-cy-h/2} ${w} ${h}`);
    const fs=Math.max(0.7,w/55);
    for(const q of p.pins){
      if(q.n==='1')el('circle',{cx:q.x,cy:-q.y,r:Math.max(q.w,q.h)/2+.5,fill:'none',stroke:'#ffd24d','stroke-width':Math.max(.25,w/150)},ov);
      el('text',{x:q.x,y:-q.y+fs*0.35,'font-size':fs,'text-anchor':'middle',fill:'#fff',stroke:'#000','stroke-width':fs*.18,'paint-order':'stroke'},ov).textContent=q.net.replace('NET_','N');}
    el('text',{x:cx,y:-y1-fs*.6,'font-size':fs*1.6,'text-anchor':'middle',fill:'#ffd24d','font-weight':'bold',stroke:'#000','stroke-width':fs*.2,'paint-order':'stroke'},ov).textContent=cur+'  '+p.val;
  } else svg.setAttribute('viewBox','-2 -102 154 104');
  const mo=document.getElementById('miniov'); mo.innerHTML='';
  if(cur){const [x0,y0,x1,y1]=D.parts[cur].bb;
    el('rect',{x:x0-1.5,y:-y1-1.5,width:x1-x0+3,height:y1-y0+3,fill:'none',stroke:'#ff3b3b','stroke-width':1.2},mo);
    el('circle',{cx:(x0+x1)/2,cy:-(y0+y1)/2,r:9,fill:'none',stroke:'#ff3b3b','stroke-width':.6,'stroke-dasharray':'2 1.5'},mo);}}
function zoomBy(f){Z=Math.max(1.2,Math.min(14,Z*f));draw()}
function whole(){cur=null;render();document.getElementById('info').innerHTML='整板：蓝框 = 这一段要焊的，绿框 = 已焊好的。点任意元件回到放大。'}
document.getElementById('svg').addEventListener('wheel',e=>{if(!cur)return;e.preventDefault();zoomBy(e.deltaY>0?1.25:0.8)},{passive:false});
document.getElementById('mini').onclick=whole;
function step(d){let i=cur?order.indexOf(cur)+d:(stage?order.indexOf(D.stages.find(s=>s.id===stage).refs[0]||order[0]):0);
  i=Math.max(0,Math.min(order.length-1,i)); select(order[i])}
document.onkeydown=e=>{if(e.key==='ArrowRight')step(1);else if(e.key==='ArrowLeft')step(-1);
  else if(e.key===' '&&cur){e.preventDefault();const dn=done();if(!dn[cur])toggle(cur);step(1)}
  else if(e.key==='Escape')whole();else if(e.key==='-')zoomBy(1.5);else if(e.key==='='||e.key==='+')zoomBy(1/1.5)};
render();
</script></body></html>"""

if __name__ == "__main__":
    main()
