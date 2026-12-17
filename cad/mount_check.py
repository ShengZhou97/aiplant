"""固定方式检查：3D 图里每个零件都要说清楚“靠什么固定在哪里”，并且按规则检查。

运行：.venv/Scripts/python.exe cad/mount_check.py [--check]
读：cad/mounts.yaml、cad/out/layout.json（先跑 cad/layout.py）、hardware/bom.yaml
写：docs/mounts.md（固定方式表 + 还没定的清单）；--check 只检查不写

检查规则（违反就失败）：
  1. 每个 3D 零件正好对上一条固定方式（没写 = 悬空）
  2. “固定到”的零件存在，而且两个零件在 3D 里挨着（间隙 ≤ 3mm；吊着的、不是实物的不查）
  3. 亚克力（前门、侧板、后板）不许拧螺丝；底板不许拧螺丝（展示盒的规矩：只在顶板开孔）
  4. 木螺丝进木头 6–10mm（顶板 12mm：太短拉不住，太长会穿透）
  5. 打印件写了材料；离 PTC / 灯板 / 铝板 / 加热垫 30mm 以内的打印件不许 PLA
  6. 写了 by（结构在哪个文件）的，文件要存在；用到的 BOM 物料 id 要存在
“待设计 / 待量 / 待定”不算失败，但会列出来，3D 图里画红框——那就是还没做完的事。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "cad/mounts.yaml"
OUT_MD = ROOT / "docs/mounts.md"
METHODS = {"screw", "wood_screw", "press", "adhesive", "rest", "hang", "insert", "zip", "self", "none"}
METHOD_CN = {"screw": "螺丝", "wood_screw": "木螺丝", "press": "压入 / 卡扣", "adhesive": "胶 / 背胶", "rest": "放着",
             "hang": "吊着", "insert": "插 / 套", "zip": "扎带", "self": "箱体本身", "none": "不是实物"}
ACRYLIC = ("前门（", "左侧板", "右侧板", "后板（")
HOT = ("暖风 PTC", "LED 植物灯板", "灯板散热铝板", "12V 加热垫")
GAP_TOL, HOT_DIST = 3.0, 30.0
BOARD_T, EMBED = 12.0, (6.0, 10.0)


def load_spec() -> list[dict]:
    return yaml.safe_load(SPEC.read_text(encoding="utf-8"))["mounts"]


def match(parts: list[dict], spec: list[dict] | None = None) -> dict[int, dict]:
    """零件序号 → 固定方式（按名字开头，取最长的那条）。cad/layout.py 也用它给 3D 预览加说明。"""
    spec = spec or load_spec()
    out = {}
    for i, p in enumerate(parts):
        hits = [m for m in spec if p["name"].startswith(m["part"])]
        if hits:
            out[i] = max(hits, key=lambda m: len(m["part"]))
    return out


def bbox(p: dict) -> tuple[float, ...]:
    if p["shape"] == "cyl":
        r = p["dia"] / 2
        if p.get("axis") == "y":
            return (p["cx"] - r, p["cy"], p["z"] - r, p["cx"] + r, p["cy"] + p["h"], p["z"] + r)
        if p.get("axis") == "x":
            return (p["cx"], p["cy"] - r, p["z"] - r, p["cx"] + p["h"], p["cy"] + r, p["z"] + r)
        return (p["cx"] - r, p["cy"] - r, p["z"], p["cx"] + r, p["cy"] + r, p["z"] + p["h"])
    return (p["x"], p["y"], p["z"], p["x"] + p["w"], p["y"] + p["d"], p["z"] + p["h"])


def gap(a: tuple, b: tuple) -> float:
    """两个包围盒之间的距离（重叠 / 套在里面算 0）。"""
    d = [max(0.0, max(a[k], b[k]) - min(a[k + 3], b[k + 3])) for k in range(3)]
    return sum(x * x for x in d) ** 0.5


def run() -> tuple[list[str], list[dict], dict]:
    L = json.loads((ROOT / "cad/out/layout.json").read_text(encoding="utf-8"))
    parts = L["parts"]
    bom_ids = {it["id"] for it in yaml.safe_load((ROOT / "hardware/bom.yaml").read_text(encoding="utf-8"))["items"]}
    spec = load_spec()
    m = match(parts, spec)
    errs: list[str] = []
    used = set()
    rows = []
    for i, p in enumerate(parts):
        short = p["name"].split("（")[0]
        if i not in m:
            errs.append(f"{short}：没写固定方式（悬空）——在 cad/mounts.yaml 里加一条")
            continue
        s = m[i]
        used.add(id(s))
        meth = s.get("method")
        if meth not in METHODS:
            errs.append(f"{short}：method “{meth}” 不认识（只能用 {', '.join(sorted(METHODS))}）")
            continue
        rows.append((p, s))
        if meth in ("self", "none"):
            continue
        host_name = s.get("to")
        if host_name:
            hosts = [q for q in parts if q["name"].startswith(host_name)]
            if not hosts:
                errs.append(f"{short}：固定到“{host_name}”，但 3D 图里没有这个零件")
            elif meth != "hang":
                g = min(gap(bbox(p), bbox(h)) for h in hosts)
                if s.get("bracket") and s.get("status") != "定":
                    s["_span"] = g                          # 支架还没画：记下它要跨多远
                elif g > GAP_TOL:
                    errs.append(f"{short}：说是固定在“{host_name}”上，但 3D 里两者相距 {g:.0f}mm（> {GAP_TOL:.0f}）——位置或固定方式有一个不对")
            if any(host_name.startswith(a) for a in ACRYLIC) and meth in ("screw", "wood_screw"):
                errs.append(f"{short}：亚克力上不许拧螺丝（改用双面胶 / 卡在顶板上）")
            if host_name.startswith("密度板底板") and meth in ("screw", "wood_screw"):
                errs.append(f"{short}：底板不打孔（漏水会顺着孔泡坏密度板），改用胶")
        elif meth not in ("rest",):
            errs.append(f"{short}：没写固定到哪个零件（to）")
        if meth == "wood_screw":
            sc = s.get("screw") or {}
            if "len" not in sc or "through" not in sc:
                errs.append(f"{short}：木螺丝要写 screw: {{len, through}}")
            else:
                e = sc["len"] - sc["through"]
                if not EMBED[0] <= e <= EMBED[1]:
                    errs.append(f"{short}：木螺丝进木头 {e:.0f}mm（要 {EMBED[0]:.0f}–{EMBED[1]:.0f}，顶板 {BOARD_T:.0f}mm）")
        printed = "brackets" in (s.get("bom") or []) or "3D 打印" in p["name"] or bool(s.get("material"))
        mat = str(s.get("material") or "")
        if printed and not mat and s.get("status") != "待定":
            errs.append(f"{short}：打印件没写材料")
        if printed:
            hot = [q for q in parts if q["name"].startswith(HOT) and q is not p]
            near = [q["name"].split("（")[0] for q in hot if gap(bbox(p), bbox(q)) <= HOT_DIST]
            if near and ("PLA" in mat.split("（")[0].upper() or not mat):          # 只看括号前的材料名（括号里可以写“不用 PLA”）
                errs.append(f"{short}：离 {'、'.join(near)} 不到 {HOT_DIST:.0f}mm，材料不能是 PLA（写的是“{mat or '没写'}”）")
        if s.get("by") and not (ROOT / s["by"]).exists():
            errs.append(f"{short}：by 写的 {s['by']} 不存在")
        for b in s.get("bom") or []:
            if b not in bom_ids:
                errs.append(f"{short}：BOM 里没有物料 id “{b}”")
    for s in spec:
        if id(s) not in used:
            errs.append(f"cad/mounts.yaml 里“{s['part']}”对不上任何 3D 零件（改名了？）")
    stats: dict[str, int] = {}
    for _, s in rows:
        if s["method"] in ("self", "none"):
            continue
        stats[s.get("status", "待定")] = stats.get(s.get("status", "待定"), 0) + 1
    return errs, rows, stats


def write_md(errs, rows, stats) -> None:
    order = ["待定", "待量", "待设计", "定"]
    L = ["# 固定方式表（每个零件靠什么固定在哪里）", "",
         "由 `cad/mount_check.py` 根据 `cad/mounts.yaml` 和 3D 布局生成，不要手改。改固定方式请改 yaml，再运行一键全检。", "",
         "**进度：** " + "，".join(f"{k} {stats.get(k, 0)} 个" for k in order) + "（箱体本身和不是实物的不算）", "",
         "- **定**：方法定了，结构也画好了（螺丝柱、卡槽、夹子在 by 那个文件里）",
         "- **待设计**：方法定了，打印结构还没画",
         "- **待量**：要等实物到货量尺寸才能画",
         "- **待定**：怎么固定还没想好", ""]
    if errs:
        L += ["## ❌ 规则检查没通过", ""] + [f"- {e}" for e in errs] + [""]
    else:
        L += ["## ✅ 规则检查全部通过", "",
              "（每个零件都有固定方式；挨着要固定的零件；亚克力和底板不打孔；木螺丝不穿透顶板；热源旁边不用 PLA）", ""]
    L += ["## 还没做完的（按先后：先想好怎么固定，再量，再画）", "", "| 状态 | 零件 | 现在的想法 | 下一步 |", "|---|---|---|---|"]
    for st in order[:3]:
        for p, s in rows:
            if s.get("status") == st:
                span = f"（支架要跨 {s['_span']:.0f}mm：{s['bracket']}）" if s.get("_span") else ""
                L.append(f"| {st} | {p['name'].split('（')[0]} | {s.get('how', '')}{span} | {s.get('todo', '')} |")
    L += ["", "## 已经定了的", "", "| 零件 | 方法 | 固定到 | 怎么做 | 结构在哪 |", "|---|---|---|---|---|"]
    for p, s in rows:
        if s.get("status") == "定":
            L.append(f"| {p['name'].split('（')[0]} | {METHOD_CN[s['method']]} | {s.get('to', '—')} | {s.get('how', '')} | {s.get('by', '—')} |")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    errs, rows, stats = run()
    if "--check" not in sys.argv:
        write_md(errs, rows, stats)
    prog = "，".join(f"{k} {v}" for k, v in sorted(stats.items(), key=lambda kv: ["定", "待设计", "待量", "待定"].index(kv[0])))
    if errs:
        print(f"❌ 固定方式：{len(errs)} 个问题（{prog}）")
        for e in errs:
            print("   -", e)
        return 1
    print(f"✅ 固定方式：每个零件都有，规则全部通过（{prog}）" + ("" if "--check" in sys.argv else f" → {OUT_MD.relative_to(ROOT)}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
