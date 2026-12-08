"""模块库检查 + 生成总结表。只依赖 pyyaml、jsonschema。

用法（在仓库根目录或 library/ 目录都可以）：
    python library/tools/check.py            # 检查，并重新生成 modules/README.md
    python library/tools/check.py --check    # 只检查；总结表和数据不一致也算失败（CI 用）

检查项：
1. 每个 YAML 符合 modules/schema.json
2. 文件放在 modules/<category>/<id>.yaml，文件名和 id 一致，id 不重复
3. 有数值的字段必须带 source；source 是网址、“实测”，或 sources 里的键名
4. 不引用 library/ 以外的文件路径（以后要拆成独立仓库）
5. 总结表由数据生成，不手写
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

LIB = Path(__file__).resolve().parent.parent
MOD = LIB / "modules"
SUMMARY = MOD / "README.md"
NUMERIC_KEYS = ("value", "min", "max")


def load_modules() -> list[tuple[Path, dict]]:
    out = []
    for path in sorted(MOD.rglob("*.yaml")):
        if "compare" in path.parts:
            continue
        out.append((path, yaml.safe_load(path.read_text(encoding="utf-8"))))
    return out


def walk_quantities(node, trail=""):
    """找出所有“带数值的字段”（dict 里有 value/min/max 且不为 null）。"""
    if isinstance(node, dict):
        if any(k in node for k in NUMERIC_KEYS + ("source",)) and any(node.get(k) is not None for k in NUMERIC_KEYS):
            yield trail, node
        for k, v in node.items():
            yield from walk_quantities(v, f"{trail}.{k}" if trail else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk_quantities(v, f"{trail}[{i}]")


def source_ok(src, sources: dict) -> bool:
    if not src:
        return False
    s = str(src)
    return s.startswith("http") or s == "实测" or s in sources


def outside_refs(node, trail=""):
    if isinstance(node, str):
        if "../" in node or node.startswith(("docs/", "cad/", "hardware/", "sim/")):
            yield trail, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from outside_refs(v, f"{trail}.{k}" if trail else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from outside_refs(v, f"{trail}[{i}]")


def check(mods) -> list[str]:
    schema = json.loads((MOD / "schema.json").read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors, seen = [], {}
    for path, d in mods:
        rel = path.relative_to(LIB).as_posix()
        for e in validator.iter_errors(d):
            errors.append(f"{rel}: 格式错误 {list(e.path)}: {e.message}")
        if not isinstance(d, dict) or "id" not in d:
            continue
        if path.stem != d["id"]:
            errors.append(f"{rel}: 文件名应为 {d['id']}.yaml")
        if path.parent.name != d.get("category"):
            errors.append(f"{rel}: 应放在 modules/{d.get('category')}/ 目录")
        if d["id"] in seen:
            errors.append(f"{rel}: id 与 {seen[d['id']]} 重复")
        seen[d["id"]] = rel
        sources = d.get("sources") or {}
        for trail, q in walk_quantities(d):
            if not source_ok(q.get("source"), sources):
                errors.append(f"{rel}: {trail} 有数值但没有可用的 source（网址、“实测”或 sources 里的键名）")
        size = (d.get("mechanical") or {}).get("size_mm") or {}
        if any(size.get(k) is not None for k in "xyz") and not source_ok(size.get("source"), sources):
            errors.append(f"{rel}: mechanical.size_mm 有数值但没有 source")
        for s in d.get("sourcing") or []:
            if s.get("price_cny") is not None and not s.get("url") and s.get("checked_by") != "human":
                errors.append(f"{rel}: 价格没有商品页链接，且不是人核实的")
        for trail, s in outside_refs(d):
            errors.append(f"{rel}: {trail} 引用了 library/ 以外的路径：{s}")
        for alt in d.get("alternatives") or []:
            pass  # 允许引用还没建条目的替代品
    return errors


def fmt_price(d) -> str:
    rows = [s for s in d.get("sourcing") or [] if s.get("price_cny") is not None]
    if not rows:
        return "待核实"
    s = sorted(rows, key=lambda r: r["date"])[-1]
    kind = "实付" if s["price_type"] == "paid" else "标价"
    return f"¥{s['price_cny']:g}（{kind}，{s['date']}）"


def fmt_lcsc(d) -> str:
    eda = d.get("eda")
    if not eda:
        return "未查"
    return eda["lcsc"] or "库里没有"


def summary(mods) -> str:
    lines = [
        "# 模块总结表",
        "",
        "> 由 `tools/check.py` 从 YAML 自动生成，**不要手改**。“待核实”表示数据还没查证。",
        "",
        "| 模块 | 做什么 | 关键参数 | 接口 | 嘉立创编号 | 价格 | 验证 | 用于 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for path, d in sorted(mods, key=lambda m: (m[1].get("category", ""), m[1].get("id", ""))):
        rel = path.relative_to(MOD).as_posix()
        proto = "、".join((d.get("interface") or {}).get("protocols") or []) or "—"
        lines.append(f"| [{d['name']}]({rel}) | {d['function']} | {d.get('summary') or '待核实'} | {proto} | {fmt_lcsc(d)} | "
                     f"{fmt_price(d)} | {d['verify_level']} | {'、'.join(d.get('used_in') or [])} |")
    compares = sorted((MOD / "compare").glob("*.md"))
    if compares:
        lines += ["", "## 对比报告", ""]
        for c in compares:
            title = c.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
            lines.append(f"- [{title}](compare/{c.name})")
    return "\n".join(lines) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    only_check = "--check" in sys.argv
    mods = load_modules()
    errors = check(mods)
    text = summary(mods)
    if only_check:
        old = SUMMARY.read_text(encoding="utf-8") if SUMMARY.exists() else ""
        if old != text:
            errors.append("modules/README.md 和数据不一致：运行 python library/tools/check.py 重新生成")
    else:
        SUMMARY.write_text(text, encoding="utf-8")
    for e in errors:
        print("❌", e)
    print(f"模块 {len(mods)} 个，问题 {len(errors)} 个")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
