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


def test_buy_lcsc_keeps_eda_designators():
    """下单换了编号（buy_lcsc）的器件，采购表里的位号仍要和 EDA 导出的 BOM 一致（2026-12-17 出过错）"""
    import csv, io
    import yaml
    board = yaml.safe_load((ROOT / "hardware/circuit/control_board.yaml").read_text(encoding="utf-8"))
    parts = board["parts"] if isinstance(board, dict) else board
    eda = {r["Supplier Part"]: r["Designator"] for r in csv.DictReader(
        io.StringIO((ROOT / "hardware/eda/control/results/bom.csv").read_text(encoding="utf-8-sig")), delimiter="\t")}
    buy = {r["LCSC Part #"]: r["Designator"] for r in csv.DictReader(
        io.StringIO((ROOT / "docs/purchase/lcsc-bom.csv").read_text(encoding="utf-8")))}
    swapped = [p for p in parts if isinstance(p, dict) and p.get("buy_lcsc")]
    assert swapped
    for p in swapped:
        assert buy[p["buy_lcsc"]] == eda[p["lcsc"]], p["value"]
