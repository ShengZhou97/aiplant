"""把嘉立创EDA 导出的 Gerber 画成一张 SVG 预览（看器件朝向、走线、铺铜用；不是给工厂的）

用法：python hardware/eda/control/pcb_view.py <Gerber 解压目录> <输出.svg> [--bottom]（翻过来看底面）
只支持嘉立创EDA 导出里用到的那部分 Gerber：圆 / 矩形 / 长圆光圈，直线、圆弧（G75），闪光，区域（G36/G37），极性（LPD/LPC）
"""
from __future__ import annotations

import math
import re
import sys
from pathlib import Path

LAYERS = [  # 文件名片段，颜色，透明度
    ("BottomLayer.GBL", "#3a66d9", 0.75),
    ("TopLayer.GTL", "#d94a3a", 0.75),
    ("TopSilkscreenLayer.GTO", "#ffffff", 0.95),
    ("BoardOutlineLayer.GKO", "#f0e000", 1.0),
]


def parse(text: str, color: str, op: float, bg: str = "#0b2a17") -> list[str]:
    fmt_dec = 6
    ap, cur = {}, None
    x = y = 0.0
    mode = "G01"
    region, rpath = False, []
    dark = True
    out = []
    scale = 1.0
    for blk in re.findall(r"%[^%]*%|[^*%\s][^*%]*\*", text):
        blk = blk.strip()
        if blk.startswith("%"):
            body = blk.strip("%").rstrip("*")
            if body.startswith("FS"):
                m = re.search(r"X(\d)(\d)", body)
                fmt_dec = int(m.group(2))
            elif body.startswith("MOIN"):
                scale = 25.4
            elif body.startswith("AD"):
                m = re.match(r"ADD(\d+)([A-Z]+),?([\d.X]*)", body)
                ap[int(m.group(1))] = (m.group(2), [float(v) * scale for v in m.group(3).split("X") if v])
            elif body.startswith("LPC"):
                dark = False
            elif body.startswith("LPD"):
                dark = True
            continue
        b = blk.rstrip("*")
        if b.startswith("G04"):
            continue
        for g in re.findall(r"G0?([0-9]+)", b.split("X")[0].split("Y")[0].split("D")[0] if not b.startswith("G") else re.match(r"(G\d+)*", b).group(0)):
            g = int(g)
            if g in (1, 2, 3):
                mode = f"G0{g}"
            elif g == 36:
                region, rpath = True, []
            elif g == 37:
                if rpath:
                    fill = color if dark else bg
                    out.append(f'<path d="{" ".join(rpath)} Z" fill="{fill}" fill-opacity="{op if dark else 1}" fill-rule="evenodd"/>')
                region = False
        m = re.search(r"D(\d+)$", b)
        if m and int(m.group(1)) >= 10 and not re.search(r"[XY]", b):
            cur = int(m.group(1))
            continue
        coords = dict((k, int(v) / 10 ** fmt_dec * scale) for k, v in re.findall(r"([XYIJ])(-?\d+)", b))
        if not m:
            continue
        d = int(m.group(1))
        nx, ny = coords.get("X", x), coords.get("Y", y)
        fill = color if dark else bg
        if d == 2:
            if region:
                rpath.append(f"M{nx:.4f},{-ny:.4f}")
        elif d == 1:
            if mode == "G01":
                seg = f"L{nx:.4f},{-ny:.4f}"
                if region:
                    rpath.append(seg)
                elif cur in ap:
                    w = ap[cur][1][0] if ap[cur][1] else 0.1
                    out.append(f'<path d="M{x:.4f},{-y:.4f} {seg}" stroke="{fill}" stroke-opacity="{op}" stroke-width="{w:.4f}" '
                               f'stroke-linecap="round" fill="none"/>')
            else:
                cx, cy = x + coords.get("I", 0), y + coords.get("J", 0)
                r = math.hypot(x - cx, y - cy)
                a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                ccw = mode == "G03"
                sweep_ang = (a1 - a0) % (2 * math.pi) if ccw else (a0 - a1) % (2 * math.pi)
                if sweep_ang == 0 and (nx, ny) == (x, y):
                    sweep_ang = 2 * math.pi
                large = 1 if sweep_ang > math.pi else 0
                sw = 0 if ccw else 1      # SVG 的 y 朝下，方向反过来
                if sweep_ang >= 2 * math.pi - 1e-9:
                    seg = (f"A{r:.4f},{r:.4f} 0 1 {sw} {2 * cx - x:.4f},{-(2 * cy - y):.4f} "
                           f"A{r:.4f},{r:.4f} 0 1 {sw} {nx:.4f},{-ny:.4f}")
                else:
                    seg = f"A{r:.4f},{r:.4f} 0 {large} {sw} {nx:.4f},{-ny:.4f}"
                if region:
                    rpath.append(seg)
                elif cur in ap:
                    w = ap[cur][1][0] if ap[cur][1] else 0.1
                    out.append(f'<path d="M{x:.4f},{-y:.4f} {seg}" stroke="{fill}" stroke-opacity="{op}" stroke-width="{w:.4f}" fill="none"/>')
        elif d == 3 and cur in ap:
            kind, p = ap[cur]
            if kind == "C":
                out.append(f'<circle cx="{nx:.4f}" cy="{-ny:.4f}" r="{p[0] / 2:.4f}" fill="{fill}" fill-opacity="{op}"/>')
            elif kind in ("R", "O"):
                w, h = p[0], p[1] if len(p) > 1 else p[0]
                rr = min(w, h) / 2 if kind == "O" else 0
                out.append(f'<rect x="{nx - w / 2:.4f}" y="{-ny - h / 2:.4f}" width="{w:.4f}" height="{h:.4f}" rx="{rr:.4f}" '
                           f'fill="{fill}" fill-opacity="{op}"/>')
        x, y = nx, ny
    return out


def drills(text: str) -> list[str]:
    tools, cur, out = {}, None, []
    for line in text.splitlines():
        line = line.strip()
        m = re.match(r"T(\d+)C([\d.]+)", line)
        if m:
            tools[m.group(1)] = float(m.group(2))
            continue
        m = re.match(r"T(\d+)$", line)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r"X(-?[\d.]+)Y(-?[\d.]+)", line)
        if m and cur in tools:
            out.append(f'<circle cx="{float(m.group(1)):.4f}" cy="{-float(m.group(2)):.4f}" r="{tools[cur] / 2:.4f}" fill="#000"/>')
    return out


BOTTOM = [
    ("BottomLayer.GBL", "#3a66d9", 0.9),
    ("BottomSilkscreenLayer.GBO", "#ffffff", 0.95),
    ("BoardOutlineLayer.GKO", "#f0e000", 1.0),
]


def render(folder: Path, out: Path, px_per_mm: float = 8, bottom: bool = False) -> None:
    """bottom=True：画底面（底层铜 + 底层丝印），左右翻过来，和人把板子翻过来看到的一样"""
    items = []
    for frag, col, op in (BOTTOM if bottom else LAYERS):
        f = next(iter(folder.glob(f"*{frag}")), None)
        if f:
            items += parse(f.read_text(encoding="utf-8", errors="replace"), col, op)
    for f in folder.glob("Drill_*.DRL"):
        items += drills(f.read_text(encoding="utf-8", errors="replace"))
    body = "\n".join(items)
    if bottom:
        body = f'<g transform="translate(150,0) scale(-1,1)">{body}</g>'
    out.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{154 * px_per_mm}" height="{104 * px_per_mm}" viewBox="-2 -102 154 104">'
        f'<rect x="-2" y="-102" width="154" height="104" fill="#0b2a17"/>' + body + "</svg>", encoding="utf-8")


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]), bottom="--bottom" in sys.argv)
