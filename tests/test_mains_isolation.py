"""220V 隔离：220V 只在箱外巴士的电源隔仓里，和水分开（读 cad/out/layout.json，不改设计文件）

对应 docs/safety-checklist.md A 节、cad/layout.py 里电源和品字插座的说明：
“水在车尾左下，220V 在车尾右边的隔仓里，左右分开、隔仓垫高。”
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def parts():
    return json.loads((ROOT / "cad/out/layout.json").read_text(encoding="utf-8"))["parts"]


def find(parts, key):
    hit = [p for p in parts if key in p["name"] and "x" in p and "w" in p]
    assert hit, f"layout 里找不到“{key}”"
    return hit[0]


def span(p, axis):
    size = {"x": "w", "y": "d", "z": "h"}[axis]
    return p[axis], p[axis] + p[size]


MAINS = ["明纬 LRS-100-12 电源", "品字插座"]          # 带 220V 的零件
WATER = ["蠕动泵", "水箱（"]                          # 带水的零件


def test_mains_parts_are_outside_the_display_box(parts):
    box_x = span(find(parts, "密度板底板"), "x")
    for name in MAINS:
        x0, _ = span(find(parts, name), "x")
        assert x0 >= box_x[1], f"{name} 伸进了展示盒（x={x0} < {box_x[1]}）"


def test_mains_parts_are_inside_the_control_box(parts):
    bus = find(parts, "控制盒 · 番茄巴士")
    for name in MAINS:
        p = find(parts, name)
        for axis in "xyz":
            a0, a1 = span(p, axis)
            b0, b1 = span(bus, axis)
            assert b0 - 0.5 <= a0 and a1 <= b1 + 6.5, f"{name} 在 {axis} 方向超出巴士（{a0}–{a1} 不在 {b0}–{b1}）"


def test_power_supply_is_beside_not_above_the_water(parts):
    psu = find(parts, "明纬 LRS-100-12 电源")
    pump = find(parts, "蠕动泵")
    assert span(psu, "x")[0] >= span(pump, "x")[1], "电源和蠕动泵左右没有分开（水在左、220V 在右）"


def test_power_supply_is_raised_against_leaks(parts):
    psu = find(parts, "明纬 LRS-100-12 电源")
    bus_floor = find(parts, "控制盒 · 番茄巴士")["z"]
    assert psu["z"] - bus_floor >= 10, f"电源隔仓没有垫高（离巴士底 {psu['z'] - bus_floor}mm，要 ≥ 10mm）"
