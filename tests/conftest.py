"""让测试能 import cad/、sim/ 下的脚本。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for sub in ("cad", "sim", "tools", "library/tools"):
    sys.path.insert(0, str(ROOT / sub))
