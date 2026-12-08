"""分步装配：检查 + 生成装配说明（第 6 步）。

用法：
    python cad/assembly.py           # 检查，并重新生成 docs/assembly.md
    python cad/assembly.py --check   # 只检查；装配说明和数据不一致也算失败（CI 用）

检查项（process.md 第 6 步关卡）：
1. 每一步 uses 里的物料都在 BOM 里
2. 每种 module / part 物料，所有步骤用掉的数量加起来 = BOM 数量
3. 每个 3D 零件只在一步里装上；show 里的每个名字都能匹配到零件
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASM = HERE / "assembly.yaml"
BOM = ROOT / "hardware" / "bom.yaml"
DOC = ROOT / "docs" / "assembly.md"
COUNTED_KINDS = ("module", "part")      # consumable / tool 可以只出现、不强制数量相等
DIRS = {"up", "front", "right", "left", "back"}


def load_steps() -> list[dict]:
    return yaml.safe_load(ASM.read_text(encoding="utf-8"))["steps"]


def load_bom() -> dict[str, dict]:
    return {r["id"]: r for r in yaml.safe_load(BOM.read_text(encoding="utf-8"))["items"]}


def load_parts() -> list[dict]:
    sys.path.insert(0, str(HERE))
    import layout  # noqa: E402  (layout 在导入时就生成零件清单)
    return layout.parts


def match(parts: list[dict], steps: list[dict]) -> tuple[list[list[int]], list[str]]:
    """每一步 show 的名字开头 → 零件序号。"""
    out, errors = [], []
    for i, s in enumerate(steps, 1):
        idx = []
        for key in s.get("show") or []:
            hit = [j for j, p in enumerate(parts) if p["name"].startswith(key)]
            if not hit:
                errors.append(f"第 {i} 步：show “{key}” 没有对应的 3D 零件")
            idx += hit
        out.append(idx)
    return out, errors


def check(parts, steps, bom) -> list[str]:
    errors = []
    used = Counter()
    for i, s in enumerate(steps, 1):
        for k in ("title", "do", "check"):
            if not s.get(k):
                errors.append(f"第 {i} 步：缺少 {k}")
        if s.get("from", "up") not in DIRS:
            errors.append(f"第 {i} 步：from 只能是 {sorted(DIRS)}")
        for bid, q in (s.get("uses") or {}).items():
            if bid not in bom:
                errors.append(f"第 {i} 步：BOM 里没有 {bid}")
            used[bid] += q
        for bid in s.get("also") or []:
            if bid not in bom:
                errors.append(f"第 {i} 步：also 里的 {bid} 不在 BOM 里")
    for bid, r in bom.items():
        if r["kind"] in COUNTED_KINDS and used[bid] != r["qty"]:
            errors.append(f"{bid}：装配步骤用了 {used[bid]}，BOM 是 {r['qty']}")
    for bid, q in used.items():
        if bid in bom and bom[bid]["kind"] not in COUNTED_KINDS and q > bom[bid]["qty"]:
            errors.append(f"{bid}：装配步骤用了 {q}，超过 BOM 的 {bom[bid]['qty']}")
    idx, merr = match(parts, steps)
    errors += merr
    seen = Counter(j for lst in idx for j in lst)
    for j, p in enumerate(parts):
        if seen[j] == 0:
            errors.append(f"3D 零件“{p['name']}”没有在任何一步装上")
        elif seen[j] > 1:
            errors.append(f"3D 零件“{p['name']}”在 {seen[j]} 步里重复出现")
    return errors


def holes(parts, board: str) -> list[dict]:
    """某块板上的开孔：位置（从前左角量）和大小，单位 mm。"""
    out = []
    base = next((p for p in parts if p.get("hole_in") == board and p.get("hole") == "board"), None)
    ox, oy = (base["x"], base["y"]) if base else (0, 0)     # 从这块板的前左角量
    for p in parts:
        if p.get("hole_in") != board or p.get("hole") == "board":
            continue
        if p["shape"] == "box":
            x, y, size = p["x"] + p["w"] / 2, p["y"] + p["d"] / 2, f"{p['w']:.0f}×{p['d']:.0f}"
        else:
            x, y, size = p["cx"], p["cy"], f"Ø{p['dia']:.0f}"
        out.append(dict(name=p["name"], x=x - ox, y=y - oy, size=p.get("hole") or size))
    return out


def viewer_data(parts) -> list[dict]:
    steps, bom = load_steps(), load_bom()
    idx, _ = match(parts, steps)
    return [dict(title=s["title"], do=s["do"], check=s["check"], parts=idx, dir=s.get("from", "up"),
                 power=bool(s.get("power")),
                 uses=[f"{bom[b]['name']} ×{q}" for b, q in (s.get("uses") or {}).items() if b in bom])
            for s, idx in zip(steps, idx)]


def render(parts, steps, bom) -> str:
    L = ["# 分步装配说明", "",
         "> 由 `cad/assembly.py` 从 `cad/assembly.yaml` 生成，**不要手改**。",
         "> 3D 分步动画：运行 `python cad/layout.py` 后打开 `cad/out/layout.html`，点“装配”。", "",
         "**一步只做一件事。第 22 步之前全部不通电。**", ""]
    for i, s in enumerate(steps, 1):
        L.append(f"## 第 {i} 步：{s['title']}" + ("　⚡ 通电" if s.get("power") else ""))
        L.append("")
        uses = s.get("uses") or {}
        if uses:
            L.append("**用到：** " + "、".join(f"{bom[b]['name']} ×{q}" for b, q in uses.items()))
            L.append("")
        for n, d in enumerate(s["do"], 1):
            L.append(f"{n}. {d}")
        if s.get("holes"):
            L += ["", "| 开孔（从这块板的前左角量孔中心） | 离左边 mm | 离前边 mm | 大小 mm |", "|---|---|---|---|"]
            for h in holes(parts, s["holes"]):
                L.append(f"| {h['name'].split('（')[0]} | {h['x']:.0f} | {h['y']:.0f} | {h['size']} |")
        L += ["", f"**检查：** {s['check']}", ""]
    return "\n".join(L) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parts, steps, bom = load_parts(), load_steps(), load_bom()
    errors = check(parts, steps, bom)
    text = render(parts, steps, bom)
    if "--check" in sys.argv:
        if not DOC.exists() or DOC.read_text(encoding="utf-8") != text:
            errors.append("docs/assembly.md 和 assembly.yaml 不一致：运行 python cad/assembly.py 重新生成")
    else:
        DOC.write_text(text, encoding="utf-8")
    for e in errors:
        print("❌", e)
    print(f"装配 {len(steps)} 步，3D 零件 {len(parts)} 个，问题 {len(errors)} 个")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
