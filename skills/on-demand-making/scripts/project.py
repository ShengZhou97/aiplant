"""按需造物项目工具：建骨架、检查关口、看进度。只用 Python 标准库（读 BOM 需要 PyYAML，没有就跳过那几项）。

用法：
    python project.py init <项目文件夹> --name "自动浇花器"     建骨架（只建不存在的文件，不覆盖）
    python project.py gate <N> [--project <项目文件夹>] [--no-run]  检查第 N 步能不能过关
    python project.py status [--project <项目文件夹>] [--no-run]    看 11 步的状态和每步检查结果

gate 的结果：✅ 过、⚠ 提醒（不挡关，但要告诉人）、❌ 不过（先修）。有 ❌ 时退出码为 1。
--no-run：不跑项目的 tools/check_all.py（它可能要十几秒）。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL / "templates"

STEPS = {1: "想法讨论", 2: "定方案", 3: "设计", 4: "BOM 与选型", 5: "按真实零件改设计",
         6: "装配、电路板、采购资料", 7: "人工审查", 8: "下单", 9: "搭建", 10: "数据分析、和设计对比", 11: "验收"}
HUMAN_GATES = {2, 7, 8, 9, 11}

# init 时复制的模板：模板文件 → 项目里的位置
INIT_FILES = {
    "status.md": "docs/status.md", "gate-log.md": "docs/gate-log.md", "devlog.md": "docs/devlog.md",
    "brief.md": "docs/brief.md", "design.md": "docs/design.md", "acceptance.md": "docs/acceptance.md",
    "review.md": "docs/review.md", "build-log.md": "docs/build/build-log.md",
    "bom.yaml": "hardware/bom.yaml", "params.json": "cad/params.json",
    "check_all.py": "tools/check_all.py", "gitignore": ".gitignore",
    "score-record.yaml": "docs/score-record.yaml",
}

OK, WARN, BAD = "✅", "⚠", "❌"


# ───────── 小工具 ─────────
def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def first(proj: Path, *names: str) -> Path | None:
    """按顺序找第一个存在的文件（支持通配符）。"""
    for n in names:
        hits = sorted(proj.glob(n)) if any(c in n for c in "*?[") else ([proj / n] if (proj / n).exists() else [])
        if hits:
            return hits[0]
    return None


def table_rows(text: str) -> list[list[str]]:
    rows = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and not re.fullmatch(r"\|[\s:|-]+\|", s):
            rows.append([c.strip() for c in s.strip("|").split("|")])
    return rows


# ───────── 读项目状态 ─────────
def load_status(proj: Path) -> dict[int, dict]:
    out = {}
    for r in table_rows(read(proj / "docs/status.md")):
        if r and r[0].isdigit() and len(r) >= 4:
            n = int(r[0])
            sym = next((s for s in ("✅", "🟡", "⬜", "↩", "❌") if s in r[3]), "")
            out[n] = {"name": r[1], "owner": r[2].replace("*", ""), "status": sym, "note": r[4] if len(r) > 4 else ""}
    return out


def load_gate_log(proj: Path) -> list[dict]:
    rows = []
    for r in table_rows(read(proj / "docs/gate-log.md"))[1:]:
        if len(r) >= 4:
            m = re.search(r"\d+", r[1])
            rows.append({"date": r[0], "step": int(m.group()) if m else None, "result": r[2], "words": r[3]})
    return rows


def human_signed(proj: Path, n: int) -> tuple[str, str]:
    st = load_status(proj).get(n, {}).get("status")
    logged = [g for g in load_gate_log(proj) if g["step"] == n and g["words"] and "回退" not in g["result"]]
    if st == "✅" and logged:
        return OK, f"人已确认（{logged[-1]['date']}：“{logged[-1]['words'][:40]}”）"
    if st == "✅":
        return WARN, "status 里是 ✅，但 gate-log.md 没有人的原话记录"
    return BAD, "人还没确认（status 不是 ✅）——这一步只能由人拍板"


# ───────── 数据检查（score.py 也用）─────────
def params_sources(proj: Path) -> tuple[int, list[str]]:
    """params.json 里装着数字的对象，有多少个、哪些没有 source / note 说明。"""
    p = proj / "cad/params.json"
    if not p.exists():
        return 0, []
    data = json.loads(read(p))
    total, missing = 0, []

    def walk(obj, path):
        nonlocal total
        if isinstance(obj, dict):
            if any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in obj.values()):
                total += 1
                if not any("source" in k or "note" in k or k.startswith("_") for k in obj):
                    missing.append(path or "（最外层）")
            for k, v in obj.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(obj, list):
            for i, v in enumerate(obj):
                walk(v, f"{path}[{i}]")

    walk(data, "")
    return total, missing


def load_bom(proj: Path) -> list[dict] | None:
    p = proj / "hardware/bom.yaml"
    if not p.exists():
        return []
    try:
        import yaml
    except ImportError:
        return None
    data = yaml.safe_load(read(p)) or {}
    items = data.get("items", data) if isinstance(data, dict) else data
    return [i for i in (items or []) if isinstance(i, dict) and i.get("id") != "example"]


def bom_issues(items: list[dict]) -> dict[str, list[str]]:
    """BOM 每行的问题，按类别分组。兼容 aiplant 旧字段（search 当货源、need 当理由）。"""
    issues = {"缺必填": [], "没写为什么要": [], "没问人有没有": [], "没有货源": [], "已选但没货源": [], "待查没写怎么量": []}
    for it in items:
        iid = str(it.get("id", "?"))
        for f in ("id", "name", "qty", "need", "status"):
            if it.get(f) in (None, ""):
                issues["缺必填"].append(f"{iid}.{f}")
        if not (it.get("why") or it.get("need")):
            issues["没写为什么要"].append(iid)
        if it.get("have") in (None, "", "ask") and it.get("buy") != "have":
            issues["没问人有没有"].append(iid)
        src = " ".join(str(it.get(k) or "") for k in ("source", "search", "lcsc", "link", "url"))
        real = bool(re.search(r"C\d{3,}|https?://|item\.taobao|tmall|人(看|核对|已|选)|实测|已有|自己打印|打印", src)) \
            or it.get("buy") in ("have", "print")
        if not src.strip() or src.strip() == "待查":
            issues["没有货源"].append(iid)
        if it.get("status") == "chosen" and not real:
            issues["已选但没货源"].append(iid)
        text = " ".join(str(v) for v in it.values())
        if ("待查" in text or "待核实" in text) and not re.search(r"量|测|核对|实测", text):
            issues["待查没写怎么量"].append(iid)
    return issues


def run_check_all(proj: Path) -> tuple[str, str]:
    script = proj / "tools/check_all.py"
    if not script.exists():
        return BAD, "没有 tools/check_all.py（一键全检）"
    py = proj / ".venv/Scripts/python.exe"
    if not py.exists():
        py = proj / ".venv/bin/python"
    exe = str(py) if py.exists() else sys.executable
    p = subprocess.run([exe, "-X", "utf8", str(script), "--check"], cwd=proj, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    tail = [l for l in (p.stdout + p.stderr).strip().splitlines() if l.strip()][-1:] or [""]
    return (OK if p.returncode == 0 else BAD), f"一键全检 --check：{tail[0]}"


# ───────── 每一步的关口 ─────────
def need_file(proj, label, *names):
    f = first(proj, *names)
    return (OK, f"{label}：{f.relative_to(proj).as_posix()}") if f else (BAD, f"缺 {label}（{' 或 '.join(names)}）")


def sections(text: str) -> dict[str, str]:
    parts = re.split(r"^(##\s+.*)$", text, flags=re.M)
    return {parts[i].strip(): re.sub(r"\s", "", parts[i + 1]) for i in range(1, len(parts) - 1, 2)}


def filled_sections(text: str, template: str) -> tuple[int, int]:
    """和模板比：内容跟模板一样（或空）的节算没填。"""
    tpl = sections(template)
    got = sections(text)
    filled = sum(1 for h, body in got.items() if body and body != tpl.get(h, ""))
    return filled, len(got)


def gate(proj: Path, n: int, run: bool = True) -> list[tuple[str, str]]:
    res: list[tuple[str, str]] = []
    status = load_status(proj)
    if not status:
        res.append((BAD, "没有 docs/status.md（先 init）"))
    for k in range(1, n):
        if status and status.get(k, {}).get("status") != "✅":
            res.append((WARN, f"前面的第 {k} 步（{STEPS[k]}）还没过关"))

    if n == 1:
        f = first(proj, "docs/brief.md")
        if f:
            a, b = filled_sections(read(f), read(TEMPLATES / "brief.md"))
            res.append((OK if a == b and b else BAD, f"brief.md 填了 {a}/{b} 节"))
        elif "头脑风暴" in read(proj / "docs/devlog.md"):
            res.append((WARN, "没有 docs/brief.md，边界问题只记在 devlog 的头脑风暴总结里"))
        else:
            res.append((BAD, "缺 docs/brief.md"))
    elif n == 2:
        res.append(need_file(proj, "方案", "docs/design.md"))
        acc = table_rows(read(proj / "docs/acceptance.md"))
        body = [r for r in acc if r and re.match(r"[A-Z]\d", r[0])]
        bad = [r[0] for r in body if len(r) < 4 or not r[2] or not r[3]]
        res.append((BAD, "缺验收表 docs/acceptance.md") if not body else
                   (OK, f"验收表 {len(body)} 条，每条都有验收方法和通过标准") if not bad else
                   (BAD, f"验收表这些条没写验收方法 / 通过标准：{'、'.join(bad)}"))
        res.append(human_signed(proj, 2))
    elif n == 3:
        res.append(need_file(proj, "尺寸表", "cad/params.json"))
        total, missing = params_sources(proj)
        if total:
            res.append((OK if not missing else WARN,
                        f"params.json：{total} 组数字，{len(missing)} 组没写来源" + (f"（{'、'.join(missing[:6])}…）" if missing else "")))
        res.append(need_file(proj, "布局 + 检查脚本", "cad/layout.py", "cad/*.py"))
        res.append(need_file(proj, "设计说明", "docs/design-notes.md", "docs/step3-design.md", "docs/design-notes*.md"))
        if run:
            res.append(run_check_all(proj))
    elif n == 4:
        items = load_bom(proj)
        if items is None:
            res.append((WARN, "没装 PyYAML，跳过 BOM 检查（pip install pyyaml）"))
        elif not items:
            res.append((BAD, "缺 hardware/bom.yaml 或里面没有零件"))
        else:
            iss = bom_issues(items)
            res.append((OK, f"BOM {len(items)} 行"))
            for k, v in iss.items():
                level = BAD if k in ("缺必填", "已选但没货源") else WARN
                if v:
                    res.append((level, f"{k}：{len(v)} 行（{'、'.join(v[:8])}{'…' if len(v) > 8 else ''}）"))
        mods = list(proj.glob("library/modules/**/*.yaml"))
        res.append((OK, f"模块库 {len(mods)} 个条目") if mods else (WARN, "模块库 library/modules/ 还是空的"))
    elif n == 5:
        res.append(need_file(proj, "改动说明", "docs/refine.md", "docs/step5-optimize.md"))
        if run:
            res.append(run_check_all(proj))
    elif n == 6:
        res.append(need_file(proj, "装配说明", "docs/assembly.md"))
        res.append(need_file(proj, "采购表", "docs/purchase.md"))
        res.append(need_file(proj, "安全检查表", "docs/safety-checklist.md"))
        if run:
            res.append(run_check_all(proj))
    elif n == 7:
        f = first(proj, "docs/review.md", "docs/review*.md")
        if not f:
            res.append((BAD, "缺审查记录 docs/review.md"))
        else:
            open_items = [r[1] for r in table_rows(read(f)) if r and r[0].isdigit() and len(r) > 3 and "⬜" in r[3]]
            res.append((OK, f"审查记录：{f.relative_to(proj).as_posix()}") if not open_items else
                       (BAD, f"审查记录还有 {len(open_items)} 条没结论"))
        res.append(human_signed(proj, 7))
    elif n == 8:
        res.append((OK, "有下单文件夹 order/") if (proj / "order").is_dir() else (WARN, "没有 order/ 下单文件夹（只在本机，不进 git）"))
        res.append(human_signed(proj, 8))
    elif n == 9:
        log = first(proj, "docs/build/build-log.md")
        rows = [r for r in table_rows(read(log))[1:] if any(r)] if log else []
        res.append((OK, f"搭建记录 {len(rows)} 条") if rows else (BAD, "搭建记录 docs/build/build-log.md 还没有内容"))
        res.append(need_file(proj, "到货清点表", "docs/build/arrival-check.md"))
        sc = read(proj / "docs/safety-checklist.md")
        left = len(re.findall(r"- \[ \]", sc))
        res.append((OK, "安全检查表全部打勾") if sc and not left else
                   (BAD, f"安全检查表还有 {left} 项没打勾") if sc else (BAD, "缺 docs/safety-checklist.md"))
        res.append(human_signed(proj, 9))
    elif n == 10:
        res.append(need_file(proj, "实测 vs 设计报告", "docs/analysis.md"))
    elif n == 11:
        acc = read(proj / "docs/acceptance.md")
        left = acc.count("⬜") + acc.count("🟡")
        res.append((OK, "验收表每条都有结论") if acc and not left else (BAD, f"验收表还有 {left} 条没结论"))
        res.append(human_signed(proj, 11))
    return res


def show(res, title) -> int:
    print(title)
    for level, msg in res:
        print(f"  {level} {msg}")
    bad = sum(1 for l, _ in res if l == BAD)
    warn = sum(1 for l, _ in res if l == WARN)
    print(f"  → {'不能过关' if bad else '可以过关'}：{bad} 个 ❌，{warn} 个 ⚠")
    return bad


# ───────── 命令 ─────────
def cmd_init(proj: Path, name: str) -> int:
    today = dt.date.today().isoformat()
    for tpl, dest in INIT_FILES.items():
        d = proj / dest
        if d.exists():
            print(f"  已有，跳过：{dest}")
            continue
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_text(read(TEMPLATES / tpl).replace("{{NAME}}", name).replace("{{DATE}}", today), encoding="utf-8")
        print(f"  新建：{dest}")
    for folder in ("library/modules", "docs/build", "order"):
        (proj / folder).mkdir(parents=True, exist_ok=True)
    print(f"\n项目“{name}”骨架建好了。下一步：和人做第 1 步想法讨论，填 docs/brief.md。")
    return 0


def cmd_status(proj: Path, run: bool) -> int:
    status = load_status(proj)
    print(f"项目：{proj}\n")
    print("| # | 步骤 | 负责 | 状态 | 关口检查 |\n|---|---|---|---|---|")
    for n, name in STEPS.items():
        st = status.get(n, {})
        res = gate(proj, n, run=False) if n <= max([k for k, v in status.items() if v["status"] in ("✅", "🟡")] or [1]) else []
        res = [r for r in res if not r[1].startswith("前面的")]
        summary = f"❌ {sum(l == BAD for l, _ in res)} · ⚠ {sum(l == WARN for l, _ in res)}" if res else ""
        print(f"| {n} | {name} | {st.get('owner', '')} | {st.get('status', '')} | {summary} |")
    if run:
        level, msg = run_check_all(proj)
        print(f"\n{level} {msg}")
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="按需造物项目工具")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("init"); a.add_argument("project"); a.add_argument("--name", required=True)
    g = sub.add_parser("gate"); g.add_argument("step", type=int); g.add_argument("--project", default=".")
    g.add_argument("--no-run", action="store_true")
    s = sub.add_parser("status"); s.add_argument("--project", default="."); s.add_argument("--no-run", action="store_true")
    args = ap.parse_args()
    if args.cmd == "init":
        return cmd_init(Path(args.project).resolve(), args.name)
    proj = Path(args.project).resolve()
    if args.cmd == "status":
        return cmd_status(proj, not args.no_run)
    if args.step not in STEPS:
        print("步骤是 1–11"); return 2
    bad = show(gate(proj, args.step, run=not args.no_run), f"第 {args.step} 步 · {STEPS[args.step]} · 关口检查")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
