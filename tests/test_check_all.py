"""tools/check_all.py：步骤表里的脚本都存在；标了支持 --check 的脚本真的认 --check"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_all", ROOT / "tools/check_all.py")
check_all = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_all)


def test_steps_exist_and_check_flag_is_real():
    for name, script, has_check, _ in check_all.STEPS:
        src = (ROOT / script).read_text(encoding="utf-8")
        assert '"--check"' in src if has_check else True, f"{name}: {script} 不认 --check"


def test_summary_line_counts_ticks():
    assert check_all.last_line("零件 3 个\n  ✅ a\n  ✅ b\n  ❌ c\n已生成") == "2 项通过，1 项不通过"
    assert check_all.last_line("x\nBOM 78 行，问题 0 个\n") == "BOM 78 行，问题 0 个"
