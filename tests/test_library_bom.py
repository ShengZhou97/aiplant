"""案例：模块库格式正确、每个数字有出处、总结表是最新的；BOM 引用的模块都存在。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run([sys.executable, *args, "--check"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def test_library_check():
    r = run("library/tools/check.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_bom_check():
    r = run("tools/bom_report.py")
    assert r.returncode == 0, r.stdout + r.stderr
