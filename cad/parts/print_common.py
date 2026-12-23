"""打印件共用的小工具：方块、圆柱、导出 + 碰撞检查。"""
from __future__ import annotations

import json
from pathlib import Path

import cadquery as cq

ROOT = Path(__file__).resolve().parents[2]
P = json.loads((ROOT / "cad/params.json").read_text(encoding="utf-8"))


def blk(x0, x1, y0, y1, z0, z1) -> cq.Workplane:
    return cq.Workplane().box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0))


def cyl_z(x, y, z0, dia, h) -> cq.Workplane:
    return cq.Workplane().center(x, y).circle(dia / 2).extrude(h).translate((0, 0, z0))


def export(name: str, pieces: dict, dummies: dict | None = None, extra: dict | None = None) -> dict:
    """pieces: 文件名 → 实体（每个一份 STL）；dummies: 零件名 → 实物占位块（不许和打印件重叠）。"""
    out = ROOT / "cad/out" / name
    out.mkdir(parents=True, exist_ok=True)
    problems, files = [], {}
    for fn, b in pieces.items():
        v = b.val().Volume()
        if v < 100:
            problems.append(f"{fn} 体积 {v:.0f} mm³（布尔运算坏了）")
        ns = len(b.solids().vals())                    # 2026-12-18 加：一个打印件必须是一整块，多出来的块打印时会掉
        if ns != 1:
            problems.append(f"{fn} 由 {ns} 块不相连的实体组成（有浮空的部分）")
        for dn, d in (dummies or {}).items():
            ov = abs(b.intersect(d).val().Volume()) if b.intersect(d).vals() else 0.0
            if ov > 1.0:
                problems.append(f"{fn} 和 {dn} 重叠 {ov:.0f} mm³")
        cq.exporters.export(b, str(out / f"{fn}.stl"))
        bb = b.val().BoundingBox()
        files[fn] = {"外形 mm": [round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1)], "体积 cm3": round(v / 1000, 1),
                     "包围盒": [round(t, 2) for t in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)]}
    info = {"文件": files, "问题": problems, **(extra or {})}
    (out / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    sizes = "，".join(f"{k} {v['外形 mm']}" for k, v in files.items())
    print(("✅" if not problems else "❌") + f" {name}：{sizes}；问题 {problems or '0 个'}")
    return info
