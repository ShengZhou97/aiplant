"""BOM 检查 + 生成给人看的 BOM 表。

用法：
    python tools/bom_report.py           # 检查，并生成 docs/bom.md
    python tools/bom_report.py --check   # 只检查（CI 用）：docs/bom.md 过期也算失败

检查项：
1. BOM 行 id 不重复
2. 写了 library 的行，模块库里必须有这个条目
3. 状态为 chosen 的模块，模块库条目不能还是 L0（必须有官方资料）
生成的表里，模块库条目的价格、验证等级直接从库里读，不手抄。
"""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BOM = ROOT / "hardware" / "bom.yaml"
OUT = ROOT / "docs" / "bom.md"
LIB = ROOT / "library" / "modules"

STATUS = {"todo": "⬜ 未开始", "research": "🔎 AI 查资料", "candidate": "🟡 有候选待人选",
          "human_page": "👤 需要人提供商品页", "chosen": "✅ 已选定"}
KIND = {"module": "电子模块", "part": "零件 / 材料", "consumable": "耗材", "tool": "工具"}


def load_library() -> dict[str, dict]:
    lib = {}
    for p in LIB.rglob("*.yaml"):
        if "compare" in p.parts:
            continue
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        lib[d["id"]] = {**d, "_path": p.relative_to(ROOT).as_posix()}
    return lib


def price(entry) -> str:
    rows = [s for s in entry.get("sourcing") or [] if s.get("price_cny") is not None]
    if not rows:
        return "待核实"
    s = sorted(rows, key=lambda r: r["date"])[-1]
    return f"¥{s['price_cny']:g}（{'实付' if s['price_type'] == 'paid' else '标价'}）"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    items = yaml.safe_load(BOM.read_text(encoding="utf-8"))["items"]
    lib = load_library()
    errors, seen = [], set()
    for it in items:
        if it["id"] in seen:
            errors.append(f"BOM id 重复：{it['id']}")
        seen.add(it["id"])
        if not it.get("name"):
            errors.append(f"{it['id']}: 缺少 name（简短中文名）")
        lid = it.get("library")
        if lid and lid not in lib:
            errors.append(f"{it['id']}: 模块库里还没有条目 {lid}")
        if lid in lib and it["status"] == "chosen" and lib[lid]["verify_level"] == "L0":
            errors.append(f"{it['id']}: 已选定，但模块库条目 {lid} 还是 L0")

    lines = ["# BOM（物料清单）", "",
             "> 由 `tools/bom_report.py` 从 `hardware/bom.yaml` 和模块库自动生成，**不要手改**。",
             "> 价格以模块库为准（标价 / 实付）。“需要人提供商品页”的行：请按“要求”一栏搜索，把 2–3 个候选页面发给 AI。", ""]
    counts = {}
    for it in items:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    lines.append("进度：" + "，".join(f"{STATUS[k]} {v}" for k, v in counts.items()))
    for kind, title in KIND.items():
        rows = [it for it in items if it["kind"] == kind]
        if not rows:
            continue
        lines += ["", f"## {title}", "", "| 项目 | 数量 | 要求 | 模块库 | 价格 | 状态 |", "|---|---|---|---|---|---|"]
        for it in rows:
            lid = it.get("library")
            if lid in lib:
                link = f"[{lid}](../{lib[lid]['_path']})（{lib[lid]['verify_level']}）"
                pr = price(lib[lid])
            else:
                link, pr = ("—" if not lid else f"{lid}（未建）"), "—"
            cmp_ = f"；对比：[{it['compare']}](../library/modules/compare/{it['compare']})" if it.get("compare") else ""
            lines.append(f"| {it.get('name', '')}（`{it['id']}`） | {it['qty']} | {it['need']}{cmp_} | {link} | {pr} | {STATUS[it['status']]} |")
    text = "\n".join(lines) + "\n"

    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            errors.append("docs/bom.md 已过期：运行 python tools/bom_report.py 重新生成")
    else:
        OUT.write_text(text, encoding="utf-8")
    for e in errors:
        print("❌", e)
    print(f"BOM {len(items)} 行，问题 {len(errors)} 个")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
