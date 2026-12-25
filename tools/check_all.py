"""一键全检：按依赖顺序跑所有生成和检查脚本，最后输出一张汇总表。

用法：
    python tools/check_all.py            # 重新生成所有图表，再检查（平时改完设计用）
    python tools/check_all.py --check    # 只检查、不写文件；生成物过期也算失败（提交前 / CI 用）
    python tools/check_all.py -v         # 同时打印每一步的完整输出

顺序：尺寸布局 → 装配 → BOM → 采购 → 电路（网表 → 原理图版面 → PCB 布局）→ 热计算 → 审核图 → pytest。
任何一步失败，汇总表标 ❌，退出码为 1；后面的步骤照样跑完，一次看到所有问题。
嘉立创EDA 那一段（hardware/eda/control/*.js）要人登录的在线编辑器，不在这里跑，见 docs/eda-workflow.md。
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (名字, 脚本, 支持 --check 吗, 生成模式额外参数)
STEPS = [
    ("打印件重新生成 + 挖孔审计", "cad/cut_audit.py", False, []),     # 2026-12-19 加：放最前面，后面的布局读的是它重新生成的 STL
    ("3D 布局 + 干涉检查", "cad/layout.py", False, []),
    ("分步装配 ↔ BOM 数量", "cad/assembly.py", True, []),
    ("固定方式（每个零件靠什么固定）", "cad/mount_check.py", True, []),
    ("顶板开孔图", "cad/top_board.py", True, ["--no-png"]),
    ("小鸟摄像头视线", "cad/camera_view.py", False, ["--check"]),
    ("BOM 检查", "tools/bom_report.py", True, []),
    ("采购表 + 立创 csv", "tools/purchase.py", True, []),
    ("控制板连接表", "hardware/circuit/netlist.py", False, []),
    ("原理图版面", "hardware/circuit/schematic.py", False, []),
    ("PCB 布局", "hardware/circuit/pcb.py", False, []),
    ("热计算报告", "sim/thermal.py", True, ["--write"]),
    ("控制板审核图", "tools/board_review.py", True, []),
    ("到货清点表", "tools/arrival_check.py", True, []),
    ("workflow 网页", "tools/workflow_page.py", True, []),
    ("网站首页", "tools/site_page.py", True, []),
]


def last_line(text: str) -> str:
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    ok_n = sum(l.startswith("✅") for l in lines)
    if ok_n:                                  # 布局这类逐项打勾的脚本：报通过几项
        return f"{ok_n} 项通过，{sum(l.startswith('❌') for l in lines)} 项不通过"
    # 优先用带“问题 / 错误”的总结行，没有就用最后一行
    for l in reversed(lines):
        if "问题" in l or "错误" in l or "passed" in l or "failed" in l:
            return l
    return lines[-1] if lines else ""


def run(cmd: list[str]) -> tuple[int, str, float]:
    t = time.time()
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONUTF8": "1"})
    return p.returncode, p.stdout + p.stderr, time.time() - t


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    check = "--check" in sys.argv
    verbose = "-v" in sys.argv
    py = sys.executable
    rows = []
    for name, script, has_check, gen_args in STEPS:
        # 检查模式：支持 --check 的加 --check，其余只跑计算、不加写文件参数
        args = (["--check"] if has_check else []) if check else gen_args
        code, out, dt = run([py, "-X", "utf8", script, *args])
        # 热计算报告里的 ❌ 是“不贴 XPS”等对照工况，不算失败，只看退出码
        bad = [l.strip() for l in out.splitlines() if l.strip().startswith("❌")] if script != "sim/thermal.py" else []
        ok = code == 0 and not bad
        rows.append((name, ok, last_line(out), dt, bad))
        if verbose or not ok:
            print(f"\n──── {name}（{script}）────\n{out.rstrip()}")
    code, out, dt = run([py, "-X", "utf8", "-m", "pytest", "-q"])
    rows.append(("pytest 回归测试", code == 0, last_line(out), dt, []))
    if verbose or code:
        print(f"\n──── pytest ────\n{out.rstrip()}")

    print(f"\n一键全检（{'只检查' if check else '生成 + 检查'}）")
    print("| | 步骤 | 结果 | 秒 |\n|---|---|---|---|")
    for name, ok, line, dt, bad in rows:
        print(f"| {'✅' if ok else '❌'} | {name} | {line[:90]} | {dt:.1f} |")
    failed = [r[0] for r in rows if not r[1]]
    print(f"\n共 {len(rows)} 步，失败 {len(failed)} 步" + (f"：{'、'.join(failed)}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
