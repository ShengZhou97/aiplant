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


def devkit_refs(comps):
    return {c["ref"] for c in comps if c["key"].startswith("mcu.")}


def test_every_gpio_reaches_the_devkit_pin(built):
    """每个 GPIO 的网络都接到两条排母上对应的开发板引脚（左排 = 官方 J1，右排第 k 脚 = 开发板 45−k 脚）"""
    comps, _, _ = built
    system = yaml.safe_load((ROOT / "hardware/circuit/system.yaml").read_text(encoding="utf-8"))
    nets, _ = netlist.devkit_nets(comps)
    by_name = {name: num for num, name in netlist.DEVKIT_PINS.items()}
    for p in system["pins"]:
        num = by_name[f"GPIO{p['gpio']}"]
        if p["gpio"] == 38:                        # 板载 RGB 灯，不外接
            assert num not in nets
        else:
            assert nets[num] == p["net"], p
    assert nets[by_name["5V"]] == "5V" and nets[1] == nets[2] == "3V3"
    assert all(nets[n] == "GND" for n, name in netlist.DEVKIT_PINS.items() if name == "G")


def test_header_mapping_matches_official_pin_order():
    """右排母座 1 脚是 GND、2 脚 TX、22 脚 GND（官方 J3）；左排 1 脚 3V3、21 脚 5V（官方 J1）"""
    R = {k: netlist.DEVKIT_PINS[n] for k, n in netlist.HEADER_R.items()}
    L = {k: netlist.DEVKIT_PINS[n] for k, n in netlist.HEADER_L.items()}
    assert (R[1], R[2], R[3], R[4], R[22]) == ("G", "TX", "RX", "GPIO1", "G")
    assert (L[1], L[3], L[21], L[22]) == ("3V3", "RST", "5V", "G")


def test_pump_gate_goes_through_harness_float_interlock(built):
    _, _, nets = built
    gate = set(nets["PUMP_G"])
    # 栅极节点：线束 2 脚（浮球回来）、AO3400A 栅极、10k 下拉、100k 去 GPIO19；GPIO 不直接接栅极
    comps = built[0]
    assert any(p.endswith(".2") and p.startswith("J") for p in gate)
    # 栅极节点：线束 2 脚、驱动芯片输入、10k 下拉、100k 去 GPIO19；GPIO 不直接接这个节点
    assert len(gate) == 4
    assert not any(p.split(".")[0] in devkit_refs(comps) for p in gate)
    u = next(c for c in comps if c["key"] == "pump.U")
    assert u["pins"][str(netlist.UCC["IN+"])] == "PUMP_G"
    assert "WATER_HIGH" in nets and len(nets["WATER_HIGH"]) == 2


def test_big_mosfets_are_driven_by_gate_driver_not_gpio(built):
    comps, _, nets = built
    for q in comp(comps, "AOD4184A"):
        gate = q["pins"][str(netlist.TO252["G"])]
        refs = {p.split(".")[0] for p in nets[gate]}
        assert not (refs & devkit_refs(comps))          # 不直接接开发板
        assert q["pins"][str(netlist.TO252["S"])] == "GND"
    for u in comp(comps, "UCC27517A"):
        assert u["pins"][str(netlist.UCC["VDD"])] == "12V"
        assert u["pins"][str(netlist.UCC["IN-"])] == "GND"


def test_electrolytic_plus_pin_on_supply(built):
    comps, _, _ = built
    caps = comp(comps, "100µF 35V 电解")
    assert len(caps) == 5
    for c in caps:
        assert c["pins"][str(netlist.ECAP["+"])] in ("12V", "5V")
        assert c["pins"][str(netlist.ECAP["-"])] == "GND"


def test_flyback_diodes_point_at_supply(built):
    comps, _, _ = built
    flyback = [c for c in comps if c["value"] in ("1N5819W", "SS34") and "续流" in c["role"]]
    assert {c["key"] for c in flyback} == {"AIR.D", "VIB.D", "pump.D"}
    for d in flyback:
        assert d["pins"][str(netlist.DIODE["K"])] in ("12V", "5V")
        assert d["pins"][str(netlist.DIODE["A"])].endswith("_LS")


def test_buck_follows_datasheet_circuit(built):
    """LM2596S-5.0：VIN 12V、ON/OFF 接地、FB 接 5V；肖特基阴极在开关节点、阳极接地；电感从开关节点到 5V"""
    comps, _, nets = built
    u = next(c for c in comps if c["key"] == "buck.U")
    P = {k: u["pins"][str(v)] for k, v in netlist.LM2596.items()}
    assert P == {"VIN": "12V", "OUT": "BUCK_SW", "GND": "GND", "FB": "5V", "ON": "GND", "TAB": "GND"}
    d = next(c for c in comps if c["key"] == "buck.D")
    assert d["pins"] == {"1": "BUCK_SW", "2": "GND"}
    assert sorted(nets["BUCK_SW"]) == sorted([f"{u['ref']}.2", f"{d['ref']}.1",
                                              f"{next(c for c in comps if c['key'] == 'buck.L')['ref']}.1"])


def test_fans_are_pwm_with_supply_always_on(built):
    """4 线 PWM 风扇（和风扇线同序）：插座 1 脚地、2 脚 12V 常通；4 脚调速只接 MOS 漏极（开漏）；3 脚转速经肖特基（阴极朝风扇）"""
    comps, _, nets = built
    for name in ("FANC", "FANE"):
        j = next(c for c in comps if c["key"] == f"{name}.J")
        assert j["pins"]["1"] == "GND" and j["pins"]["2"] == "12V"
        assert len(nets[j["pins"]["4"]]) == 2              # 插座 + MOS 漏极
        d = next(c for c in comps if c["key"] == f"{name}.D")
        assert d["pins"][str(netlist.DIODE["K"])] == j["pins"]["3"]


def test_leak_module_power_is_switched(built):
    """漏水模块 VCC 来自 P-MOS 漏极；上拉也接受控电源（断电时不倒灌）；栅极上拉到 3V3（复位时关）"""
    comps, _, nets = built
    q = next(c for c in comps if c["key"] == "leak.Q")
    assert q["value"] == "AO3401A" and q["pins"][str(netlist.SOT23["S"])] == "3V3"
    assert q["pins"][str(netlist.SOT23["D"])] == "LEAK_VCC"
    j = next(c for c in comps if c["key"] == "leak.J")
    assert j["pins"]["1"] == "LEAK_VCC"
    r = next(c for c in comps if c["key"] == "leak.R")
    assert set(r["pins"].values()) == {"LEAK", "LEAK_VCC"}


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
    """PCB 布局：所有器件都摆了、不重叠、不出板边、离安装孔够远；大电流铜只碰自己网络的焊盘"""
    comps, placed, errors = pcb.build()
    assert errors == [] and len(placed) == len(comps)
    e2, _ = pcb.check(placed)
    assert e2 == []
    assert pcb.check_copper(placed, pcb.power_copper(pcb.layout())) == []


def test_pcb_antenna_keepout_is_empty():
    """ESP32 天线禁布区里没有器件、没有手画铜和过孔（2026-12-10）"""
    _, placed, _ = pcb.build()
    P = pcb.layout()
    keep = pcb.keepouts(P)
    cu = pcb.power_copper(P)
    cu["vias"] += pcb.stitching(placed, cu, keep)
    for k in keep:
        assert not any(pcb._overlap(k, b) for c in placed for b in c["cy"])
        assert not any(k[0] <= v["x"] <= k[2] and k[1] <= v["y"] <= k[3] for v in cu["vias"])
        assert all(pcb._seg_rect_gap(a, b, k) > 0 for t in cu["tracks"] for a, b in zip(t["pts"], t["pts"][1:]))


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
