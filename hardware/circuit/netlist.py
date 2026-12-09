"""控制板器件级连接表（第 6 步，原理图的数据源）

输入：
  hardware/circuit/system.yaml        GPIO → 网络名、IO 扩展引脚
  hardware/circuit/control_board.yaml 每种器件的嘉立创编号和数量
  library/modules/mcu/esp32-s3-devkitc-1.yaml  开发板的嘉立创编号
输出：
  hardware/circuit/netlist.json       每个器件：位号、编号、所在图页、放置坐标、每个引脚接哪个网络
  docs/wiring.md                      接线表（给装配第 21 步用：每个插座的每根线接什么）

引脚号全部来自嘉立创EDA：把器件放到原理图上，用 sch_SourcePin.getGeometry 读出来（2026-12-08）。
运行：python hardware/circuit/netlist.py [--check]
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CIRCUIT = ROOT / "hardware" / "circuit"

# ---- 引脚表（嘉立创EDA 实测）----
# 开发板 C20541519：引脚号 → 引脚名
DEVKIT_PINS = {
    1: "3V3", 2: "3V3", 3: "RST", 4: "GPIO4", 5: "GPIO5", 6: "GPIO6", 7: "GPIO7", 8: "GPIO15",
    9: "GPIO16", 10: "GPIO17", 11: "GPIO18", 12: "GPIO8", 13: "GPIO3", 14: "GPIO46", 15: "GPIO9",
    16: "GPIO10", 17: "GPIO11", 18: "GPIO12", 19: "GPIO13", 20: "GPIO14", 21: "5V", 22: "G",
    23: "G", 24: "G", 25: "GPIO19", 26: "GPIO20", 27: "GPIO21", 28: "GPIO47", 29: "GPIO48",
    30: "GPIO45", 31: "GPIO0", 32: "GPIO35", 33: "GPIO36", 34: "GPIO37", 35: "GPIO38",
    36: "GPIO39", 37: "GPIO40", 38: "GPIO41", 39: "GPIO42", 40: "GPIO2", 41: "GPIO1",
    42: "RX", 43: "TX", 44: "G",
}
# PCF8574DWR C2652271
PCF_PINS = {"A0": 1, "A1": 2, "A2": 3, "P0": 4, "P1": 5, "P2": 6, "P3": 7, "GND": 8,
            "P4": 9, "P5": 10, "P6": 11, "P7": 12, "INT": 13, "SCL": 14, "SDA": 15, "VCC": 16}
SOT23 = {"G": 1, "S": 2, "D": 3}          # AO3400A C700953、2N7002 C727149
TO252 = {"G": 1, "D": 2, "S": 3}          # AOD4184A C99124
UCC = {"VDD": 1, "GND": 2, "IN+": 3, "IN-": 4, "OUT": 5}   # UCC27517A C2653784
DIODE = {"K": 1, "A": 2}                  # 1N5819W C2905650、SMBJ15A C357961
ECAP = {"+": 1, "-": 2}                   # C3339：1 脚在直线极板一侧（符号源文件核对）

PAGES = {
    "P1": "电源、主控、屏幕",
    "P2": "传感器和输入",
    "P3": "小电流负载（AO3400A）",
    "P4": "蠕动泵联锁、大电流负载（UCC27517A + AOD4184A）",
}


def load(name: str) -> dict:
    return yaml.safe_load((CIRCUIT / name).read_text(encoding="utf-8"))


class Board:
    def __init__(self, board_parts: list[dict]):
        self.by_value = {}
        for p in board_parts:
            self.by_value[str(p["value"])] = p
        self.comps: list[dict] = []
        self.count = Counter()
        self.page = "P1"
        self.row = 0
        self.col = 0

    # 放置：每个图页按“行”排，一行是一组（一个通道 / 一个插座和它的电阻）
    def new_row(self):
        if self.col:
            self.row += 1
        self.col = 0

    def set_page(self, page: str):
        self.page, self.row, self.col = page, 0, 0

    def add(self, prefix: str, value: str, pins: dict, *, lcsc: str | None = None,
            nc: tuple = (), role: str = "", x: float | None = None, y: float | None = None) -> dict:
        part = self.by_value.get(value)
        if lcsc is None:
            if part is None:
                raise KeyError(f"control_board.yaml 里没有 {value}")
            lcsc = part["lcsc"]
        self.count[prefix] += 1
        ref = f"{prefix}{self.count[prefix]}"
        if x is None:
            x = 110 + self.col * 185
            y = 765 - self.row * 90
            self.col += 1
        comp = {"ref": ref, "value": value, "lcsc": lcsc, "page": self.page, "x": x, "y": y,
                "pins": {str(k): v for k, v in pins.items()}, "nc": [str(n) for n in nc], "role": role}
        self.comps.append(comp)
        return comp

    # ---- 常用小块 ----
    def res(self, value, a, b, role=""):
        return self.add("R", value, {1: a, 2: b}, role=role)

    def cap(self, value, a, b, role=""):
        return self.add("C", value, {1: a, 2: b}, role=role)

    def conn(self, value, nets: list, role: str, nc=()):
        pins = {i + 1: n for i, n in enumerate(nets) if n is not None}
        return self.add("J", value, pins, nc=nc, role=role)


def gpio_nets(system: dict) -> dict[int, str]:
    return {p["gpio"]: p["net"] for p in system["pins"]}


def build() -> tuple[list[dict], dict]:
    system = load("system.yaml")
    board_yaml = load("control_board.yaml")
    devkit_lcsc = yaml.safe_load((ROOT / "library/modules/mcu/esp32-s3-devkitc-1.yaml")
                                 .read_text(encoding="utf-8"))["eda"]["lcsc"]
    g = gpio_nets(system)
    exp = {e["port"]: e["net"] for e in system["expander_pins"]}
    b = Board(board_yaml["parts"])

    # ================= P1 电源、主控、屏幕 =================
    b.set_page("P1")
    b.conn("KF301-5.0-2P", ["12V", "GND"], "12V 电源输入（保险丝在板外电源线上）")
    b.add("D", "SMBJ15A", {DIODE["K"]: "12V", DIODE["A"]: "GND"}, role="12V 输入防浪涌")
    b.add("C", "100µF 35V 电解", {ECAP["+"]: "12V", ECAP["-"]: "GND"}, role="12V 储能")
    b.add("C", "100µF 35V 电解", {ECAP["+"]: "12V", ECAP["-"]: "GND"}, role="12V 储能")
    b.conn("XH-4A", ["12V", "GND", "5V", "GND"], "5V 降压模块（1 输入 12V、2 地、3 输出 5V、4 地）")
    b.cap("100nF", "5V", "GND", "5V 去耦")
    b.new_row()
    b.conn("XH-2A", ["5V", "GND"], "摄像头 XIAO ESP32S3 Sense 供电")
    b.conn("XH-4A", ["3V3", "GND", g[40], g[41]], "屏幕 A：VCC、GND、SCK(CLK)、MOSI(DIN)")
    b.conn("XH-4A", [g[42], g[47], g[48], g[14]], "屏幕 B：CS、DC、RST、BL")
    b.new_row()
    # 开发板：大符号单独放在右边
    used = {f"GPIO{k}": v for k, v in g.items() if k != 38}   # GPIO38 是板载 RGB 灯，不外接
    pins, nc = {}, []
    for num, name in DEVKIT_PINS.items():
        if name == "3V3":
            pins[num] = "3V3"
        elif name == "5V":
            pins[num] = "5V"
        elif name == "G":
            pins[num] = "GND"
        elif name in used:
            pins[num] = used[name]
        else:
            nc.append(num)
    b.add("U", "ESP32-S3-DevKitC-1", pins, lcsc=devkit_lcsc, nc=tuple(nc),
          role="开发板（插在两条 1×22 母座上）", x=585, y=430)

    # ================= P2 传感器和输入 =================
    b.set_page("P2")
    b.conn("XH-4A", ["3V3", "GND", "I2C0_SDA", "I2C0_SCL"], "箱内温湿度 AHT20（I2C0）")
    b.res("4.7kΩ", "I2C0_SDA", "3V3", "I2C0 SDA 上拉")
    b.res("4.7kΩ", "I2C0_SCL", "3V3", "I2C0 SCL 上拉")
    b.cap("100nF", "3V3", "GND", "3V3 去耦（传感器插座旁）")
    b.new_row()
    b.conn("XH-4A", ["3V3", "GND", "I2C1_SDA", "I2C1_SCL"], "箱外温湿度 AHT20（I2C1）")
    b.conn("XH-4A", ["3V3", "GND", "I2C1_SDA", "I2C1_SCL"], "TVOC SGP40（I2C1）")
    b.res("4.7kΩ", "I2C1_SDA", "3V3", "I2C1 SDA 上拉")
    b.res("4.7kΩ", "I2C1_SCL", "3V3", "I2C1 SCL 上拉")
    b.cap("100nF", "3V3", "GND", "3V3 去耦（传感器插座旁）")
    b.new_row()
    b.conn("XH-4A", ["5V", "GND", "CO2_TX", "CO2_RX"],
           "CO₂ MH-Z19C：1 Vin(5V)、2 GND、3 传感器 TX（→GPIO18）、4 传感器 RX（←GPIO17）")
    b.conn("XH-3A", ["3V3", "GND", "WATER_TEMP"], "水温 DS18B20：1 红 3V3、2 黑 地、3 黄 数据")
    b.res("4.7kΩ", "WATER_TEMP", "3V3", "DS18B20 单总线上拉")
    b.new_row()
    pcf = {PCF_PINS["VCC"]: "3V3", PCF_PINS["GND"]: "GND",
           PCF_PINS["A0"]: "GND", PCF_PINS["A1"]: "GND", PCF_PINS["A2"]: "GND",
           PCF_PINS["SDA"]: "I2C1_SDA", PCF_PINS["SCL"]: "I2C1_SCL",
           PCF_PINS["P0"]: exp["P0"], PCF_PINS["P1"]: exp["P1"], PCF_PINS["P2"]: exp["P2"]}
    pcf_nc = (PCF_PINS["P3"], PCF_PINS["P4"], PCF_PINS["P5"], PCF_PINS["P6"], PCF_PINS["P7"], PCF_PINS["INT"])
    b.add("U", "PCF8574DWR", pcf, nc=pcf_nc, role="IO 扩展，地址 0x20（A0–A2 接地），只做输入", x=990, y=420)
    b.cap("100nF", "3V3", "GND", "PCF8574 去耦")
    b.conn("XH-2A", [exp["P0"], "GND"], "低水位浮球（闭合 = 低水位）")
    b.res("10kΩ", exp["P0"], "3V3", "低水位上拉")
    b.new_row()
    b.conn("XH-3A", ["3V3", "GND", exp["P1"]], "漏水检测模块：1 VCC、2 GND、3 DO")
    b.res("10kΩ", exp["P1"], "3V3", "漏水上拉")
    b.conn("XH-2A", [g[4]], "触摸电极（只用 1 脚，单根线，尽量短）", nc=(2,))
    b.new_row()

    # ================= P3 小电流负载 =================
    b.set_page("P3")

    def small(net_en, name, load_pins, role, *, supply="12V", diode=True, tach=None, fet="AO3400A"):
        gate = f"{name}_G"
        ls = f"{name}_LS"
        b.res("100Ω", net_en, gate, f"{role} 栅极串联")
        b.res("10kΩ", gate, "GND", f"{role} 栅极下拉（复位时负载保持关）")
        b.add("Q", fet, {SOT23["G"]: gate, SOT23["S"]: "GND", SOT23["D"]: ls}, role=f"{role} 低边开关")
        if diode:
            b.add("D", "1N5819W", {DIODE["K"]: supply, DIODE["A"]: ls}, role=f"{role} 续流")
        b.conn(load_pins[0], [supply if n == "+" else ls if n == "-" else n for n in load_pins[1]], role)
        if tach:
            b.res("10kΩ", tach, "3V3", f"{role} 转速线上拉（按开漏处理）")
        b.new_row()

    small(g[5], "LED", ("KF301-5.0-2P", ["+", "-"]), "LED 灯板", diode=False)
    small(g[7], "FANC", ("XH-3A", ["+", "-", g[39]]), "循环风扇（1 红 12V、2 黑 低边、3 黄 转速）", tach=g[39])
    small(g[15], "FANE", ("XH-3A", ["+", "-", exp["P2"]]), "排气风扇（1 红 12V、2 黑 低边、3 黄 转速）", tach=exp["P2"])
    small(g[16], "AIR", ("KF301-5.0-2P", ["+", "-"]), "气泵")
    small(g[12], "VIB", ("XH-2A", ["+", "-"]), "振动马达（5V）", supply="5V")
    # 蜂鸣器：2N7002，有源蜂鸣器自带驱动，不加续流
    b.res("100Ω", g[13], "BUZ_G", "蜂鸣器栅极串联")
    b.res("10kΩ", "BUZ_G", "GND", "蜂鸣器栅极下拉")
    b.add("Q", "2N7002", {SOT23["G"]: "BUZ_G", SOT23["S"]: "GND", SOT23["D"]: "BUZ_LS"}, role="蜂鸣器低边开关")
    b.conn("XH-2A", ["5V", "BUZ_LS"], "有源蜂鸣器 5V（1 正、2 负）")
    b.new_row()
    # ================= P4 大电流负载 =================
    b.set_page("P4")
    # 蠕动泵：栅极信号经线束到方向开关和高水位浮球再回来（硬件防溢出联锁）
    b.res("100Ω", g[2], "PUMP_EN_R", "蠕动泵使能串联（之后经方向开关第 3 组、高水位浮球）")
    b.conn("XH-4A", ["PUMP_EN_R", "PUMP_G", g[20], "GND"],
           "泵控制线束：1 去方向开关第 3 组、2 回栅极（浮球后）、3 方向开关第 4 组、4 地")
    b.res("10kΩ", "PUMP_G", "GND", "蠕动泵栅极下拉（浮球断开 = 泵停）")
    b.res("100kΩ", "PUMP_G", g[19], "GPIO19 读栅极节点（高水位）")
    b.res("10kΩ", g[20], "3V3", "方向开关上拉")
    b.new_row()
    b.add("Q", "AO3400A", {SOT23["G"]: "PUMP_G", SOT23["S"]: "GND", SOT23["D"]: "PUMP_LS"}, role="蠕动泵低边开关")
    b.add("D", "1N5819W", {DIODE["K"]: "12V", DIODE["A"]: "PUMP_LS"}, role="蠕动泵续流（在方向开关之前）")
    b.conn("KF301-5.0-2P", ["12V", "PUMP_LS"], "蠕动泵电源：去方向开关第 1、2 组（换向）再到泵")
    b.new_row()


    def power(net_en, name, role):
        drv, gate, ls = f"{name}_DRV", f"{name}_G", f"{name}_LS"
        b.res("10kΩ", net_en, "GND", f"{role} 驱动输入下拉")
        b.add("U", "UCC27517A", {UCC["VDD"]: "12V", UCC["GND"]: "GND", UCC["IN+"]: net_en,
                                 UCC["IN-"]: "GND", UCC["OUT"]: drv}, role=f"{role} 栅极驱动")
        b.cap("10µF 25V", "12V", "GND", f"{role} 驱动 VDD 储能")
        b.cap("100nF", "12V", "GND", f"{role} 驱动 VDD 去耦")
        b.new_row()
        b.res("100Ω", drv, gate, f"{role} 栅极串联")
        b.res("10kΩ", gate, "GND", f"{role} 栅极下拉")
        b.add("Q", "AOD4184A", {TO252["G"]: gate, TO252["D"]: ls, TO252["S"]: "GND"}, role=f"{role} 低边开关")
        b.conn("KF301-5.0-2P", ["12V", ls], f"{role}（1 正 12V、2 负 低边）")
        b.new_row()

    power(g[1], "PTC", "暖风 PTC")
    power(g[6], "HEAT", "加热垫（经硬件温控器）")
    b.conn("KF301-5.0-2P", ["12V", "GND"], "硬件温控器供电")

    return b.comps, {"board": board_yaml, "pages": PAGES}


def nets_of(comps: list[dict]) -> dict[str, list[str]]:
    nets = defaultdict(list)
    for c in comps:
        for pin, net in c["pins"].items():
            nets[net].append(f"{c['ref']}.{pin}")
    return dict(sorted(nets.items()))


def check(comps: list[dict], board_yaml: dict) -> list[str]:
    problems = []
    # 1. 数量和 control_board.yaml 一致（按嘉立创编号）
    used = Counter(c["lcsc"] for c in comps)
    for p in board_yaml["parts"]:
        if p.get("lcsc") is None:
            continue
        if used.get(p["lcsc"], 0) != p["qty"]:
            problems.append(f"{p['value']}（{p['lcsc']}）清单 {p['qty']} 个，连接表用了 {used.get(p['lcsc'], 0)} 个")
    listed = {p["lcsc"] for p in board_yaml["parts"]}
    for lc in used:
        if lc not in listed and not lc.startswith("C2054"):
            problems.append(f"{lc} 不在 control_board.yaml 里")
    # 2. 每个网络至少两个引脚（不然就是悬空线）
    for net, pins in nets_of(comps).items():
        if len(pins) < 2:
            problems.append(f"网络 {net} 只有 1 个引脚：{pins}")
    # 3. 引脚不能既接网络又标不连接；位号唯一；坐标在 A4 图纸内（0–1170 × 0–825）
    refs = Counter(c["ref"] for c in comps)
    problems += [f"位号重复 {r}" for r, n in refs.items() if n > 1]
    for c in comps:
        both = set(c["pins"]) & set(c["nc"])
        if both:
            problems.append(f"{c['ref']} 引脚 {sorted(both)} 既接网络又标不连接")
        if not (40 <= c["x"] <= 1130 and 40 <= c["y"] <= 785):
            problems.append(f"{c['ref']} 放在图纸外 ({c['x']}, {c['y']})")
        if c["x"] > 420 and c["y"] < 230:   # 右下角是标题栏（约 x>465、y<190）
            problems.append(f"{c['ref']} 压到标题栏 ({c['x']}, {c['y']})")
    return problems


def wiring_md(comps: list[dict]) -> str:
    lines = ["# 控制板接线表", "",
             "> 由 `python hardware/circuit/netlist.py` 从 `hardware/circuit/system.yaml` 和 `control_board.yaml` 生成，不要手改。",
             "> 装配第 21 步（接线）照这张表做：每个插座 1 脚在丝印方块焊盘那一侧。", "",
             "| 位号 | 插座 | 接什么 | 1 脚 | 2 脚 | 3 脚 | 4 脚 |", "|---|---|---|---|---|---|---|"]
    for c in comps:
        if not c["ref"].startswith("J"):
            continue
        n = 4 if "4A" in c["value"] else 3 if "3A" in c["value"] else 2
        cells = [c["pins"].get(str(i), "不接" if str(i) in c["nc"] else "") for i in range(1, n + 1)]
        cells += [""] * (4 - len(cells))
        lines.append(f"| {c['ref']} | {c['value']} | {c['role']} | " + " | ".join(cells) + " |")
    lines += ["", "## 开发板引脚", "", "| 引脚号 | 引脚名 | 网络 |", "|---|---|---|"]
    u = next(c for c in comps if c["value"] == "ESP32-S3-DevKitC-1")
    for num, name in DEVKIT_PINS.items():
        net = u["pins"].get(str(num), "不接")
        lines.append(f"| {num} | {name} | {net} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    comps, meta = build()
    problems = check(comps, meta["board"])
    nets = nets_of(comps)
    out = {"pages": meta["pages"], "components": comps, "nets": nets}
    if "--check" not in sys.argv:
        (CIRCUIT / "netlist.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        (ROOT / "docs" / "wiring.md").write_text(wiring_md(comps), encoding="utf-8")
    print(f"器件 {len(comps)} 个，网络 {len(nets)} 个，问题 {len(problems)} 个")
    for p in problems:
        print("  -", p)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
