"""给 aiplant 打分（满分 100，目标 90）。

用法：
    python tools/score.py            # 打分，打印结果
    python tools/score.py --write    # 同时写进 docs/score-report.md
    python tools/score.py --no-run   # 不跑一键全检（快，但检查分记 0）

真正的打分程序在 skill 里（skills/on-demand-making/scripts/score.py），别的项目也用同一个；
这里只是在 aiplant 根目录上调用它。评分标准见 docs/scoring.md，人工评分项见 docs/score-record.yaml。
"""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.argv = [sys.argv[0], "--project", str(ROOT), *sys.argv[1:]]
runpy.run_path(str(ROOT / "skills/on-demand-making/scripts/score.py"), run_name="__main__")
