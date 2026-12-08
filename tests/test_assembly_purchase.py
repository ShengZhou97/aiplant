"""案例：装配步骤用到的零件和 BOM 数量一致（第 6 步关卡）；采购清单和控制板器件清单一致。"""
import copy
import subprocess
import sys
from pathlib import Path

import assembly
import purchase

ROOT = Path(__file__).resolve().parent.parent
PARTS, STEPS, BOM = assembly.load_parts(), assembly.load_steps(), assembly.load_bom()


def run(*args):
    return subprocess.run([sys.executable, *args, "--check"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def test_assembly_matches_bom_and_3d():
    assert assembly.check(PARTS, STEPS, BOM) == []


def test_assembly_catches_wrong_quantity():
    """故意把一步里 AO3400A 的数量改错，检查必须报出来。"""
    steps = copy.deepcopy(STEPS)
    s = next(s for s in steps if "mos-driver" in (s.get("uses") or {}))
    s["uses"]["mos-driver"] -= 1
    assert any("mos-driver" in e for e in assembly.check(PARTS, steps, BOM))


def test_assembly_catches_part_never_installed():
    """故意删掉一步里的 3D 零件，检查必须报“没有在任何一步装上”。"""
    steps = copy.deepcopy(STEPS)
    s = next(s for s in steps if "高水位浮球" in (s.get("show") or []))
    s["show"].remove("高水位浮球")
    assert any("高水位浮球" in e for e in assembly.check(PARTS, steps, BOM))


def test_assembly_doc_up_to_date():
    r = run("cad/assembly.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_purchase_lists_consistent_and_up_to_date():
    r = run("tools/purchase.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_purchase_catches_board_quantity_mismatch():
    items, board, _ = purchase.load()
    board = copy.deepcopy(board)
    next(p for p in board if p.get("bom") == "mos-power")["qty"] = 3
    assert any("mos-power" in e for e in purchase.check(items, board))
