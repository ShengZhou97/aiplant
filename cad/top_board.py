"""顶板俯视图：开孔、灯板铝板、吊架 → docs/top_board.svg（+ docs/top_board.png，有 Edge 时）

从上往下看（画线那一面），前门在下。坐标从顶板前左角量，单位 mm。数据来自 cad/out/layout.json
（先跑 cad/layout.py）和 cad/params.json，不手写孔位。
用法：python cad/top_board.py [--no-png] [--check]
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAYOUT = ROOT / "cad" / "out" / "layout.json"
OUT = ROOT / "docs" / "top_board.svg"
PNG = ROOT / "docs" / "top_board.png"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")

S, M = 2.6, 70
TOP = 100                            # 标题占的高度                       # 每 mm 像素、页边


def build() -> str:
    d = json.loads(LAYOUT.read_text(encoding="utf-8"))
    P, parts = d["params"], d["parts"]
    top = next(p for p in parts if p.get("hole_in") == "wood_top" and p.get("hole") == "board")
    ox, oy, tw, td = top["x"], top["y"], top["w"], top["d"]
    X = lambda x: M + (x - ox) * S                     # 顶板坐标 → 像素
    Y = lambda y: TOP + (td - (y - oy)) * S              # 前在下
    mm = lambda v: v * S
    ta = P["acrylic_t"]
    W = P["box"]["inner_w"] + 2 * ta
    D = P["box"]["inner_d"] + 2 * ta
    lp = P["lamp"]["plate"]
    plate = next(p for p in parts if "铝板" in p["name"])
    lamp = next(p for p in parts if p["name"].startswith("LED 植物灯板"))
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{mm(tw) + 2 * M + 330:.0f}" height="{mm(td) + TOP + 60:.0f}" '
         'font-family="Microsoft YaHei, sans-serif" font-size="13">',
         '<rect width="100%" height="100%" fill="#fff"/>',
         f'<text x="{M}" y="30" font-size="20" font-weight="bold">顶板俯视图（从上往下看 = 画线那一面，前门在下）</text>',
         f'<text x="{M}" y="52" fill="#555">坐标都从顶板前左角量到孔中心，单位 mm。顶板 {tw:.0f}×{td:.0f}×{P["wood_t"]}，比亚克力外框每边多 {-ox:.0f}mm</text>']
    # 顶板、亚克力
    o.append(f'<rect x="{X(ox)}" y="{Y(oy + td)}" width="{mm(tw)}" height="{mm(td)}" fill="#e7cfa6" stroke="#8a6a3a" stroke-width="2"/>')
    o.append(f'<rect x="{X(0)}" y="{Y(D)}" width="{mm(W)}" height="{mm(D)}" fill="none" stroke="#5aa9e6" stroke-width="2" stroke-dasharray="6 4"/>')
    o.append(f'<rect x="{X(ta)}" y="{Y(D - ta)}" width="{mm(W - 2 * ta)}" height="{mm(D - 2 * ta)}" fill="none" stroke="#5aa9e6" stroke-width="1"/>')
    # 铝板（切两个角）
    x0, y0, x1, y1 = plate["x"], plate["y"], plate["x"] + plate["w"], plate["y"] + plate["d"]
    a, b = lp["chamfer_front_left"], lp["chamfer_back_right"]
    pts = [(x0 + a, y0), (x1, y0), (x1, y1 - b), (x1 - b, y1), (x0, y1), (x0, y0 + a)]
    o.append('<polygon points="' + " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in pts) +
             '" fill="#b0b7bf" fill-opacity="0.45" stroke="#6b737b" stroke-width="2"/>')
    # 灯板（圆形）
    lcx, lcy, lr = lamp["cx"], lamp["cy"], lamp["dia"] / 2
    o.append(f'<circle cx="{X(lcx)}" cy="{Y(lcy)}" r="{mm(lr)}" fill="#fff6c2" fill-opacity="0.6" stroke="#d4a800" stroke-width="2" stroke-dasharray="5 3"/>')
    o.append(f'<text x="{X(lcx)}" y="{Y(lcy) - 8}" text-anchor="middle" fill="#8a6d00" font-size="14">LED 灯板 Ø{lamp["dia"]:.0f}</text>')
    o.append(f'<text x="{X(lcx)}" y="{Y(lcy) + 12}" text-anchor="middle" fill="#8a6d00">拧在铝板下面</text>')
    # 吊架（从 layout 读外包盒）+ 顶板底面的木螺丝引孔 + 铝板上的 M3 孔
    hg = lp["hanger"]
    span = hg["tab_in"] + hg["gap"] - 1 + hg["web_t"] + hg["flange_out"]
    pilots, m3 = [], []
    for p in parts:
        if not p["name"].startswith("灯板吊架"):
            continue
        o.append(f'<rect x="{X(p["x"])}" y="{Y(p["y"] + p["d"])}" width="{mm(p["w"])}" height="{mm(p["d"])}" fill="#ff9f43" fill-opacity="0.75" stroke="#b35900"/>')
        side = p["name"].split("·")[1][0]
        mx, my = p["x"] + p["w"] / 2, p["y"] + p["d"] / 2
        k = hg["wood_screw_pitch"] / 2
        if side in "左右":
            sx = p["x"] + (25 if side == "右" else span - 25)
            pilots += [(sx, my - k), (sx, my + k)]
            m3.append((p["x"] + (6 if side == "右" else span - 6), my))
        else:
            sy = p["y"] + (25 if side == "后" else span - 25)
            pilots += [(mx - k, sy), (mx + k, sy)]
            m3.append((mx, p["y"] + (6 if side == "后" else span - 6)))
    for x, y in pilots:
        o.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="4" fill="#fff" stroke="#b35900" stroke-width="2"/>')
    for x, y in m3:
        o.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="3.5" fill="#333"/>')
    # 开孔
    rows = []
    col = {"进气": "#2e86de", "排气": "#10ac84", "穿线": "#555", "吊线": "#e1a100"}
    for p in parts:
        if p.get("hole_in") != "wood_top" or p.get("hole") == "board":
            continue
        if p["shape"] == "box":
            cx, cy = p["x"] + p["w"] / 2, p["y"] + p["d"] / 2
            o.append(f'<rect x="{X(p["x"])}" y="{Y(p["y"] + p["d"])}" width="{mm(p["w"])}" height="{mm(p["d"])}" fill="none" stroke="#10ac84" stroke-dasharray="4 3"/>')
            dia = 35.0
        else:
            cx, cy, dia = p["cx"], p["cy"], p["dia"]
        c = next((v for k, v in col.items() if k in p["name"]), "#c0392b")
        o.append(f'<circle cx="{X(cx)}" cy="{Y(cy)}" r="{max(mm(dia / 2), 4)}" fill="{c}" fill-opacity="0.35" stroke="{c}" stroke-width="2.5"/>')
        o.append(f'<line x1="{X(cx) - 6}" y1="{Y(cy)}" x2="{X(cx) + 6}" y2="{Y(cy)}" stroke="#000"/><line x1="{X(cx)}" y1="{Y(cy) - 6}" x2="{X(cx)}" y2="{Y(cy) + 6}" stroke="#000"/>')
        rows.append((p["name"].split("（")[0], cx - ox, cy - oy, p.get("hole") or f"Ø{dia:.0f}", c))
    for i, (n, x, y, size, c) in enumerate(rows, 1):
        p = next(q for q in parts if q["name"].startswith(n))
        cx = p.get("cx") if p["shape"] == "cyl" else p["x"] + p["w"] / 2
        cy = p.get("cy") if p["shape"] == "cyl" else p["y"] + p["d"] / 2
        o.append(f'<circle cx="{X(cx) + 16}" cy="{Y(cy) - 16}" r="10" fill="{c}"/><text x="{X(cx) + 16}" y="{Y(cy) - 12}" text-anchor="middle" fill="#fff" font-weight="bold">{i}</text>')
    # 方向
    o.append(f'<text x="{X(ox + tw / 2)}" y="{Y(oy) + 28}" text-anchor="middle" font-size="16" font-weight="bold">前（门）</text>')
    o.append(f'<text x="{X(ox + tw / 2)}" y="{Y(oy + td) - 10}" text-anchor="middle" font-size="16">后</text>')
    o.append(f'<text x="{X(ox) - 12}" y="{Y(oy + td / 2)}" text-anchor="end" font-size="16">左</text>')
    o.append(f'<text x="{X(ox + tw) + 12}" y="{Y(oy + td / 2)}" font-size="16">右</text>')
    # 右边说明
    tx = X(ox + tw) + 50
    ty = Y(oy + td) + 10
    L = ["<tspan font-weight='bold' font-size='15'>开孔（孔中心，从前左角量）</tspan>"]
    for i, (n, x, y, size, c) in enumerate(rows, 1):
        L.append(f"<tspan fill='{c}' font-weight='bold'>{i} {n}</tspan>")
        L.append(f"   离左 {x:g}、离前 {y:g}；{size.split('（')[0]}")
    L += ["", "<tspan font-weight='bold' font-size='15'>吊在顶板下面的（不开孔）</tspan>",
          f"灰色：铝板 {plate['w']:.0f}×{plate['d']:.0f}×{lp['t']}，顶板下 {lp['air_gap']}mm",
          f"   前左角切 {a}×{a}（让进气管）",
          f"   后右角切 {b}×{b}（让穿线孔）",
          "黄色虚线：LED 灯板，拧在铝板下面",
          "橙色：4 个吊架（cad/parts/lamp_hanger.py）",
          "白圈：吊架木螺丝引孔，在顶板<tspan font-weight='bold'>底面</tspan>钻 Ø2.5",
          "   深 8mm，<tspan font-weight='bold'>不钻穿</tspan>（ST3.5×12）",
          "黑点：铝板上钻 Ø3.4（M3×10 挂铝板）",
          "绿色虚线方框：40mm 排气风扇，放在顶板上面",
          "   （罩子里），盖住 Ø35 孔",
          "", "<tspan font-weight='bold' font-size='15'>线</tspan>",
          "棕色：顶板外形；蓝色虚线：亚克力外框；",
          "蓝色细线：箱子内壁（250×250）"]
    for i, t in enumerate(L):
        o.append(f'<text x="{tx}" y="{ty + i * 21}">{t}</text>')
    o.append("</svg>")
    return "\n".join(o)


def main() -> int:
    svg = build()
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == svg
        print("✅ docs/top_board.svg 是最新的" if ok else "❌ docs/top_board.svg 不是最新的：运行 python cad/top_board.py")
        return 0 if ok else 1
    OUT.write_text(svg, encoding="utf-8")
    if "--no-png" not in sys.argv and EDGE.exists():
        import re
        w, h = re.search(r'width="(\d+)" height="(\d+)"', svg).groups()
        import tempfile
        prof = Path(tempfile.gettempdir()) / "aiplant-edge-headless"   # 单独的配置目录：人开着 Edge 时也能截图
        subprocess.run([str(EDGE), "--headless", "--disable-gpu", f"--user-data-dir={prof}", f"--window-size={w},{h}",
                        f"--screenshot={PNG.as_posix()}", OUT.as_uri()], capture_output=True, timeout=60)
    print(f"✅ 写好 {OUT.relative_to(ROOT)}" + ("（+ png）" if PNG.exists() else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
