"""生成到货清点表：docs/build/arrival-check.md（第 9 步搭建的第一件事）

数据来自 docs/purchase.md 的采购表（人下单用的那份）。每一行：东西、数量、到了没有（打勾）、
到货要测什么（从“选择 / 要求”两栏里摘出含“到货 / 实测 / 量 / 万用表 / 试放”的句子）。
表是生成的，不要手改：可以打印出来打勾；实测结果告诉 AI，记进 docs/build/build-log.md 和模块库。

用法：python tools/arrival_check.py [--check]
  --check  只检查 docs/build/arrival-check.md 是不是最新的，不写文件
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "purchase.md"
OUT = ROOT / "docs" / "build" / "arrival-check.md"

KEY = re.compile(r"到货|实测|先量|量出|量盖|量内腔|量开孔|量厚度|万用表|试放")


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def measure_notes(text: str) -> list[str]:
    out = []
    for s in re.split(r"[。；]", text):
        s = re.sub(r"\*\*|https?://\S+", "", s).strip(" ，,")
        if KEY.search(s) and s not in out:
            out.append(s)
    return out


def build() -> tuple[str, int, int]:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    out = ["# 到货清点表", "",
           "> 由 `tools/arrival_check.py` 从 [purchase.md](../purchase.md) 生成，**不要手改**。可以打印出来打勾。",
           "> 实测结果直接告诉 AI（拍照或报数字），AI 记进 [build-log.md](build-log.md) 和模块库；和设计不一样的，AI 先改设计再往下装。",
           ""]
    n_rows = n_meas = 0
    section = ""
    head: list[str] = []
    for i, line in enumerate(lines):
        if line.startswith("## "):
            section, head = line[3:].strip(), []
            continue
        if not line.startswith("| ") or line.startswith("|---"):
            continue
        c = cells(line)
        if i + 1 < len(lines) and lines[i + 1].startswith("|---"):      # 表头
            head = c
            out += ["", f"## {section}", "", "| 到了 | 东西 | 数量 | 到货要测 / 核对 | 实测结果 |", "|---|---|---|---|---|"]
            continue
        if not head or len(c) != len(head):
            continue
        row = dict(zip(head, c))
        name = row.get("物料") or row.get("器件", c[0])
        if "位号" in row:
            name = f"{name}（{row['位号']}）"
        skip = {"物料", "器件", "位号", "数量", "封装"}
        notes = measure_notes(" 。".join(v for k, v in row.items() if k not in skip))
        n_rows += 1
        n_meas += bool(notes)
        todo = "<br>".join(f"☐ {s}" for s in notes) if notes else "看外观、数数量"
        out.append(f"| ☐ | {name} | {row.get('数量', '')} | {todo} | |")
    out += ["", f"共 {n_rows} 行，其中 {n_meas} 行到货要实测。", ""]
    return "\n".join(out), n_rows, n_meas


def main() -> int:
    text, n_rows, n_meas = build()
    if "--check" in sys.argv:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old != text:
            print(f"❌ {OUT.relative_to(ROOT)} 不是最新的：运行 python tools/arrival_check.py")
            return 1
        print(f"✅ 到货清点表是最新的（{n_rows} 行，{n_meas} 行要实测）")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"✅ 写好 {OUT.relative_to(ROOT)}：{n_rows} 行，{n_meas} 行到货要实测")
    return 0


if __name__ == "__main__":
    sys.exit(main())
