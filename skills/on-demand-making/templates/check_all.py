"""一键全检：按顺序跑所有生成和检查脚本，最后输出汇总表。任何一步失败退出码为 1。

用法：
    python tools/check_all.py            # 重新生成所有图表，再检查
    python tools/check_all.py --check    # 只检查、不写文件；生成物过期也算失败
把项目自己的脚本加进 STEPS（名字、脚本路径、支不支持 --check）。
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [
    # ("3D 布局 + 干涉检查", "cad/layout.py", False),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    check = "--check" in sys.argv
    rows = []
    for name, script, has_check in STEPS:
        args = ["--check"] if (check and has_check) else []
        p = subprocess.run([sys.executable, "-X", "utf8", script, *args], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
        out = p.stdout + p.stderr
        ok = p.returncode == 0 and not any(l.strip().startswith("❌") for l in out.splitlines())
        rows.append((name, ok))
        if not ok:
            print(f"\n──── {name}（{script}）────\n{out.rstrip()}")
    print("\n| | 步骤 |\n|---|---|")
    for name, ok in rows:
        print(f"| {'✅' if ok else '❌'} | {name} |")
    failed = [n for n, ok in rows if not ok]
    print(f"\n共 {len(rows)} 步，失败 {len(failed)} 步")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
