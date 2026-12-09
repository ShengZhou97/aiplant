"""控制板器件级连接表（hardware/circuit/netlist.py）和嘉立创EDA 原理图的一致性"""
import importlib.util
import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


netlist = _load(ROOT / "hardware/circuit/netlist.py", "netlist")
draw = _load(ROOT / "hardware/eda/control/draw.py", "draw")


@pytest.fixture(scope="module")
def built():
    comps, meta = netlist.build()
    return comps, meta, netlist.nets_of(comps)


def comp(comps, value, role_part=""):
    return [c for c in comps if c["value"] == value and role_part in c["role"]]


def test_no_problems_and_counts_match_board_list(built):
    comps, meta, _ = built
    assert netlist.check(comps, meta["board"]) == []


def test_every_gpio_reaches_the_devkit_pin(built):
    comps, _, _ = built
    system = yaml.safe_load((ROOT / "hardware/circuit/system.yaml").read_text(encoding="utf-8"))
    u = comp(comps, "ESP32-S3-DevKitC-1")[0]
    by_name = {name: num for num, name in netlist.DEVKIT_PINS.items()}
    for p in system["pins"]:
        pin = str(by_name[f"GPIO{p['gpio']}"])
        if p["gpio"] == 38:                        # 板载 RGB 灯，不外接
            assert pin in u["nc"]
        else:
            assert u["pins"][pin] == p["net"], p


def test_pump_gate_goes_through_harness_float_interlock(built):
    _, _, nets = built
    gate = set(nets["PUMP_G"])
    # 栅极节点：线束 2 脚（浮球回来）、AO3400A 栅极、10k 下拉、100k 去 GPIO19；GPIO 不直接接栅极
    assert any(p.endswith(".2") and p.startswith("J") for p in gate)
    assert len(gate) == 4
    assert not any(p.startswith("U1.") for p in gate)
    assert "WATER_HIGH" in nets and len(nets["WATER_HIGH"]) == 2


def test_big_mosfets_are_driven_by_gate_driver_not_gpio(built):
    comps, _, nets = built
    for q in comp(comps, "AOD4184A"):
        gate = q["pins"][str(netlist.TO252["G"])]
        refs = {p.split(".")[0] for p in nets[gate]}
        assert not any(r == "U1" for r in refs)          # 不直接接开发板
        assert q["pins"][str(netlist.TO252["S"])] == "GND"
    for u in comp(comps, "UCC27517A"):
        assert u["pins"][str(netlist.UCC["VDD"])] == "12V"
        assert u["pins"][str(netlist.UCC["IN-"])] == "GND"


def test_electrolytic_plus_pin_on_12v(built):
    comps, _, _ = built
    caps = comp(comps, "100µF 35V 电解")
    assert len(caps) == 2
    for c in caps:
        assert c["pins"][str(netlist.ECAP["+"])] == "12V"
        assert c["pins"][str(netlist.ECAP["-"])] == "GND"


def test_flyback_diodes_point_at_supply(built):
    comps, _, _ = built
    for d in comp(comps, "1N5819W"):
        assert d["pins"][str(netlist.DIODE["K"])] in ("12V", "5V")
        assert d["pins"][str(netlist.DIODE["A"])].endswith("_LS")


def test_protel_parser():
    text = "(\nGND\nC1-2 CAP-2 Passive\nU1-22 ESP-G Passive\n)\n(\n12V\nC1-1 CAP-1 Input\n)\n"
    assert draw.parse_protel(text) == {"GND": {"C1.2", "U1.22"}, "12V": {"C1.1"}}


def test_eda_schematic_matches_netlist():
    """嘉立创EDA 导出的网表要和 netlist.json 完全一致（没跑过 draw.py 就跳过）"""
    exported = ROOT / "hardware/eda/control/results/netlist_protel2.net"
    if not exported.exists():
        pytest.skip("还没在嘉立创EDA 里画过（python hardware/eda/control/draw.py --session …）")
    data = json.loads((ROOT / "hardware/circuit/netlist.json").read_text(encoding="utf-8"))
    got = draw.parse_protel(exported.read_text(encoding="utf-8"))
    assert draw.compare(data["nets"], got) == []
    drc = json.loads((ROOT / "hardware/eda/control/results/drc.json").read_text(encoding="utf-8"))
    assert not [d for d in drc if d.get("type") == "error"]


schematic = _load(ROOT / "hardware/circuit/schematic.py", "schematic")


def test_block_layout_connects_exactly_the_netlist():
    """功能块版面：按坐标重算连通关系 = 连接表；器件都摆了、都在框里、不压标题栏"""
    comps, _ = schematic.netlist.build()
    d = schematic.layout(comps)
    errors, warns = schematic.check(d, comps)
    assert errors == []
    # 允许的提醒只有导线交叉（I²C0 的 SCL 上拉要跨过 SDA）
    assert all("交叉" in w for w in warns), warns


def test_block_layout_catches_a_wrong_wire():
    """故意把一个下拉电阻接到错的网络上，检查要能发现"""
    comps, _ = schematic.netlist.build()
    d = schematic.layout(comps)
    P = d.pages["P3"]
    q = d.pin("LED.Q", 1)
    P["wires"].append([[q[0], q[1]], [q[0], q[1] - 20]])
    P["flags"].append({"type": "Ground", "net": "GND", "x": q[0], "y": q[1] - 20, "rot": 0})
    errors, _ = schematic.check(d, comps)
    assert any("LED_G" in e for e in errors)


pcb = _load(ROOT / "hardware/circuit/pcb.py", "pcb")


def test_pcb_layout_places_everything_without_collisions():
    """PCB 布局：84 个器件都摆了、不重叠、不出板边、离安装孔够远；大电流铜只碰自己网络的焊盘"""
    comps, placed, errors = pcb.build()
    assert errors == [] and len(placed) == len(comps)
    e2, _ = pcb.check(placed)
    assert e2 == []
    assert pcb.check_copper(placed, pcb.power_copper(pcb.layout())) == []


def test_pcb_power_copper_check_catches_a_short():
    """故意把 12V 母线挪到端子 2 脚（负载负端）上，检查要能发现"""
    _, placed, _ = pcb.build()
    cu = pcb.power_copper(pcb.layout())
    bus = cu["tracks"][0]
    bus["pts"] = [(x, y + 3.5) for x, y in bus["pts"]]
    assert any("12V" in e for e in pcb.check_copper(placed, cu))


def test_pcb_exported_netlist_matches():
    """嘉立创EDA PCB 导出的网表和连接表一致，DRC 没有错误，没有没布通的飞线"""
    res = ROOT / "hardware/eda/control/results/pcb_check.json"
    if not res.exists():
        pytest.skip("还没在嘉立创EDA 里布过线（python hardware/eda/control/pcb_run.py --session …）")
    s = json.loads(res.read_text(encoding="utf-8"))["summary"]
    assert s["netlistDiff"] == [] and s["drc"] == 0 and s["ratlines"] == 0
