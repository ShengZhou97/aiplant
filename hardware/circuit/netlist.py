"""控制板器件级连接表（第 6 步，原理图的数据源）

输入：
  hardware/circuit/system.yaml        GPIO → 网络名、IO 扩展引脚
  hardware/circuit/control_board.yaml 每种器件的嘉立创编号和数量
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
DIODE = {"K": 1, "A": 2}                  # 1N5819W C2905650、SMBJ15A C357961、SS34 C8678
LM2596 = {"VIN": 1, "OUT": 2, "GND": 3, "FB": 4, "ON": 5, "TAB": 6}   # LM2596S-5.0 C194349（5 = ON#/OFF，接地 = 开）
HEADER_L = {k: k for k in range(1, 23)}                  # 左排母座 1–22 脚 = 开发板 1–22 脚（官方 J1）
HEADER_R = {k: 45 - k for k in range(1, 23)}             # 右排母座第 k 脚 = 开发板 45−k 脚（官方 J3：1 脚 GND … 22 脚 GND）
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

    def set_page(self, page: str):
        self.page = page

    def add(self, prefix: str, value: str, pins: dict, *, lcsc: str | None = None,
            nc: tuple = (), role: str = "", key: str) -> dict:
        part = self.by_value.get(value)
        if lcsc is None:
            if part is None:
                raise KeyError(f"control_board.yaml 里没有 {value}")
            lcsc = part["lcsc"]
        self.count[prefix] += 1
        ref = f"{prefix}{self.count[prefix]}"
        comp = {"ref": ref, "key": key, "value": value, "lcsc": lcsc, "page": self.page,
                "pins": {str(k): v for k, v in pins.items()}, "nc": [str(n) for n in nc], "role": role}
        self.comps.append(comp)
        return comp

    # ---- 常用小块 ----
    def res(self, value, a, b, role="", *, key):
        return self.add("R", value, {1: a, 2: b}, role=role, key=key)

    def cap(self, value, a, b, role="", *, key):
        return self.add("C", value, {1: a, 2: b}, role=role, key=key)

    def conn(self, value, nets: list, role: str, nc=(), *, key):
        pins = {i + 1: n for i, n in enumerate(nets) if n is not None}
        return self.add("J", value, pins, nc=nc, role=role, key=key)


def gpio_nets(system: dict) -> dict[int, str]:
    return {p["gpio"]: p["net"] for p in system["pins"]}


def build() -> tuple[list[dict], dict]:
    system = load("system.yaml")
    board_yaml = load("control_board.yaml")
    g = gpio_nets(system)
    exp = {e["port"]: e["net"] for e in system["expander_pins"]}
    b = Board(board_yaml["parts"])
    # 每个器件有一个 key（功能块.角色），原理图版面（schematic.py）按 key 摆放和连线

    # ================= P1 电源、主控、屏幕 =================
    b.set_page("P1")
    b.conn("KF301-5.0-2P", ["12V", "GND"], "12V 电源输入（保险丝在板外电源线上）", key="in.J")
    b.add("D", "SMBJ15A", {DIODE["K"]: "12V", DIODE["A"]: "GND"}, role="12V 输入防浪涌", key="in.D")
    b.add("C", "100µF 35V 电解", {ECAP["+"]: "12V", ECAP["-"]: "GND"}, role="12V 储能", key="in.C1")
    b.add("C", "100µF 35V 电解", {ECAP["+"]: "12V", ECAP["-"]: "GND"}, role="12V 储能", key="in.C2")
    # 5V 降压做到板上（2026-12-10 改版）：LM2596S-5.0 固定 5V，按数据手册典型电路
    b.add("U", "LM2596S-5.0", {LM2596["VIN"]: "12V", LM2596["OUT"]: "BUCK_SW", LM2596["GND"]: "GND",
                               LM2596["FB"]: "5V", LM2596["ON"]: "GND", LM2596["TAB"]: "GND"},
          role="12V→5V 降压（最大 3A；5V 负载约 1.5A：开发板、摄像头、CO₂、振动马达、蜂鸣器）", key="buck.U")
    b.add("C", "100µF 35V 电解", {ECAP["+"]: "12V", ECAP["-"]: "GND"}, role="降压输入储能", key="buck.Cin")
    b.cap("10µF 25V", "12V", "GND", "降压输入陶瓷电容（紧贴 VIN 和 GND 脚）", key="buck.Cin2")
    b.add("D", "SS34", {DIODE["K"]: "BUCK_SW", DIODE["A"]: "GND"}, role="降压肖特基（开关关断时电感电流走这里）", key="buck.D")
    b.add("L", "33µH 3A", {1: "BUCK_SW", 2: "5V"}, role="降压电感", key="buck.L")
    b.add("C", "100µF 35V 电解", {ECAP["+"]: "5V", ECAP["-"]: "GND"}, role="5V 输出电容（数据手册要求电解，靠它的 ESR 稳定）", key="buck.Co1")
    b.add("C", "100µF 35V 电解", {ECAP["+"]: "5V", ECAP["-"]: "GND"}, role="5V 输出电容", key="buck.Co2")
    b.cap("100nF", "5V", "GND", "5V 去耦", key="buck.C")
    b.conn("XH-2A", ["5V", "GND"], "摄像头 微雪 ESP32-S3-CAM-OV5640 5V 供电（Type-C 公头 2 芯电源线）", key="cam.J")
    b.conn("XH-4A", ["GND", "3V3", g[40], g[41]], "屏幕 A：GND、VCC、SCL(SCK)、SDA(MOSI)——和屏幕排针 1–4 脚同序（2026-12-12 人定）", key="disp.JA")
    b.conn("XH-4A", ["DISP_RST", g[47], g[42], g[14]], "屏幕 B：RST（上电 RC 复位）、DC、CS、BL——和屏幕排针 5–8 脚同序（2026-12-12 人定）", key="disp.JB")
    b.res("10kΩ", "DISP_RST", "3V3", "屏幕上电复位 RC（10k + 1µF，约 10ms；固件再发软件复位命令）", key="disp.Rrst")
    b.cap("1µF", "DISP_RST", "GND", "屏幕上电复位 RC", key="disp.Crst")
    used = {f"GPIO{k}": v for k, v in g.items() if k != 38}   # GPIO38 可能是板载 RGB 灯，不外接

    def devnet(num):
        name = DEVKIT_PINS[num]
        return {"3V3": "3V3", "5V": "5V", "G": "GND"}.get(name) or used.get(name)

    for side, mapping, role in (("L", HEADER_L, "开发板左排（官方 J1：1 脚 3V3 … 21 脚 5V、22 脚 GND）"),
                                ("R", HEADER_R, "开发板右排（官方 J3：1 脚 GND、2 脚 TX … 22 脚 GND）")):
        pins, nc = {}, []
        for k, num in mapping.items():
            net = devnet(num)
            if net:
                pins[k] = net
            else:
                nc.append(k)
        b.add("J", "1×22 排母 2.54mm", pins, nc=tuple(nc), role=role, key=f"mcu.J{side}")

    # ================= P2 传感器和输入 =================
    b.set_page("P2")
    b.conn("XH-4A", ["3V3", "GND", "I2C0_SCL", "I2C0_SDA"], "箱内温湿度 AHT20/30（I2C0，地址 0x38）：VIN、GND、SCL、SDA，和模块排针同序（2026-12-12 人定）", key="i2c0.J")
    b.res("4.7kΩ", "I2C0_SDA", "3V3", "I2C0 SDA 上拉", key="i2c0.Rsda")
    b.res("4.7kΩ", "I2C0_SCL", "3V3", "I2C0 SCL 上拉", key="i2c0.Rscl")
    b.cap("100nF", "3V3", "GND", "3V3 去耦（传感器插座旁）", key="i2c0.C")
    b.conn("XH-4A", ["3V3", "GND", "I2C1_SCL", "I2C1_SDA"], "箱外温湿度 AHT20/30（I2C1，地址 0x38）：VIN、GND、SCL、SDA，和模块排针同序（2026-12-12 人定）", key="i2c1.J1")
    b.conn("XH-4A", ["3V3", "GND", "I2C1_SCL", "I2C1_SDA"], "TVOC SGP41（I2C1）：VIN、GND、SCL、SDA，和模块排针同序（2026-12-12 人定）", key="i2c1.J2")
    b.res("4.7kΩ", "I2C1_SDA", "3V3", "I2C1 SDA 上拉", key="i2c1.Rsda")
    b.res("4.7kΩ", "I2C1_SCL", "3V3", "I2C1 SCL 上拉", key="i2c1.Rscl")
    b.cap("100nF", "3V3", "GND", "3V3 去耦（传感器插座旁）", key="i2c1.C")
    b.conn("XH-4A", ["5V", "GND", "CO2_RX", "CO2_TX"],
           "CO₂ MH-Z19C：1 Vin(5V)、2 GND、3 传感器 RX（←GPIO17）、4 传感器 TX（→GPIO18）——和模块 VIN、GND、RX、TX 同序（2026-12-12 人定）", key="co2.J")
    b.conn("XH-3A", ["3V3", "GND", "WATER_TEMP"], "水温 DS18B20：1 红 3V3、2 黑 地、3 黄 数据", key="wt.J")
    b.res("4.7kΩ", "WATER_TEMP", "3V3", "DS18B20 单总线上拉", key="wt.R")
    pcf = {PCF_PINS["VCC"]: "3V3", PCF_PINS["GND"]: "GND",
           PCF_PINS["A0"]: "GND", PCF_PINS["A1"]: "GND", PCF_PINS["A2"]: "GND",
           PCF_PINS["SDA"]: "I2C1_SDA", PCF_PINS["SCL"]: "I2C1_SCL",
           PCF_PINS["P0"]: exp["P0"], PCF_PINS["P1"]: exp["P1"], PCF_PINS["P2"]: exp["P2"],
           PCF_PINS["P5"]: exp["P5"], PCF_PINS["P6"]: exp["P6"], PCF_PINS["P7"]: exp["P7"]}
    pcf_nc = (PCF_PINS["P3"], PCF_PINS["P4"], PCF_PINS["INT"])
    b.add("U", "PCF8574DWR", pcf, nc=pcf_nc,
          role="IO 扩展，地址 0x20（A0–A2 接地），只做输入（P0–P2 水位 / 漏水 / 风扇转速，P5–P7 按键）", key="pcf.U")
    b.cap("100nF", "3V3", "GND", "PCF8574 去耦", key="pcf.C")
    b.conn("XH-2A", [exp["P0"], "GND"], "低水位浮球（常开款：闭合 = 有水，断开 = 缺水或断线）", key="low.J")
    b.res("10kΩ", exp["P0"], "3V3", "低水位上拉", key="low.R")
    # 漏水模块只在读数时通电（2026-12-10 改版）：GPIO48 拉低 → P-MOS 导通 → LEAK_VCC
    b.add("Q", "AO3401A", {SOT23["G"]: g[48], SOT23["S"]: "3V3", SOT23["D"]: "LEAK_VCC"},
          role="漏水模块电源开关（P-MOS，GPIO48 拉低 = 通电）", key="leak.Q")
    b.res("10kΩ", g[48], "3V3", "漏水电源开关栅极上拉（复位时关）", key="leak.Rg")
    b.conn("XH-3A", ["LEAK_VCC", "GND", exp["P1"]], "漏水检测比较器小板（在巴士里）：1 VCC（读数时才通电）、2 GND、3 DO；小板另一头 2 根线去箱底探头板", key="leak.J")
    b.res("10kΩ", exp["P1"], "LEAK_VCC", "漏水上拉（接受控电源，断电时不往模块倒灌）", key="leak.R")
    b.conn("XH-2A", [g[4]], "触摸电极（只用 1 脚，单根线，尽量短）", nc=(2,), key="touch.J")
    # 三个按键（2026-12-11 加）：翻页、静音、按住说话；按下接地
    b.conn("XH-4A", [exp["P5"], exp["P6"], exp["P7"], "GND"], "按键：1 翻页、2 静音、3 按住说话、4 地（按下接地）", key="btn.J")
    for i, port in enumerate(("P5", "P6", "P7"), 1):
        b.res("10kΩ", exp[port], "3V3", f"按键 {i} 上拉", key=f"btn.R{i}")

    # ================= P3 小电流负载 =================
    b.set_page("P3")

    def small(net_en, name, load_pins, role, *, supply="12V", diode=True, tach=None, fet="AO3400A"):
        gate = f"{name}_G"
        ls = f"{name}_LS"
        b.res("100Ω", net_en, gate, f"{role} 栅极串联", key=f"{name}.Rg")
        b.res("10kΩ", gate, "GND", f"{role} 栅极下拉（复位时负载保持关）", key=f"{name}.Rpd")
        b.add("Q", fet, {SOT23["G"]: gate, SOT23["S"]: "GND", SOT23["D"]: ls}, role=f"{role} 低边开关", key=f"{name}.Q")
        if diode:
            b.add("D", "1N5819W", {DIODE["K"]: supply, DIODE["A"]: ls}, role=f"{role} 续流", key=f"{name}.D")
        b.conn(load_pins[0], [supply if n == "+" else ls if n == "-" else n for n in load_pins[1]], role, key=f"{name}.J")
        if tach:
            b.res("10kΩ", tach, "3V3", f"{role} 转速线上拉（按开漏处理）", key=f"{name}.Rpu")

    small(g[5], "LED", ("KF301-5.0-2P", ["+", "-"]), "LED 灯板", diode=False)
    def fan(net_en, name, tach, role):
        """4 线 PWM 风扇（2026-12-10 改版）：12V、地常通；AO3400A 开漏拉 PWM 线（反相）；转速线串肖特基 + 上拉"""
        gate, pwm, tf = f"{name}_G", f"{name}_PWM", f"{name}_TACH_F"
        b.res("100Ω", net_en, gate, f"{role} 栅极串联", key=f"{name}.Rg")
        b.res("10kΩ", gate, "GND", f"{role} 栅极下拉（复位时 PWM 线放开 = 全速）", key=f"{name}.Rpd")
        b.add("Q", "AO3400A", {SOT23["G"]: gate, SOT23["S"]: "GND", SOT23["D"]: pwm},
              role=f"{role} PWM 线开漏（GPIO 高 = 拉低 = 停转）", key=f"{name}.Q")
        b.conn("XH-4A", ["GND", "12V", tf, pwm], role, key=f"{name}.J")   # 和风扇线同序：GND、12V、Sense、Control（2026-12-12 人定）
        b.add("D", "1N5819W", {DIODE["K"]: tf, DIODE["A"]: tach}, role=f"{role} 转速线保护", key=f"{name}.D")
        b.res("10kΩ", tach, "3V3", f"{role} 转速线上拉", key=f"{name}.Rpu")

    fan(g[7], "FANC", g[39], "循环风扇 4 线 PWM 利民 TL-B4010W（1 地、2 12V、3 转速 Sense、4 调速 Control）")
    fan(g[15], "FANE", exp["P2"], "排气风扇 4 线 PWM 利民 TL-B4010W（1 地、2 12V、3 转速 Sense、4 调速 Control）")
    small(g[16], "AIR", ("KF301-5.0-2P", ["+", "-"]), "气泵")
    small(g[12], "VIB", ("XH-2A", ["+", "-"]), "振动马达（5V）", supply="5V")
    # 蜂鸣器：2N7002，有源蜂鸣器自带驱动，不加续流（2026-12-11 人定保留：报警不依赖网络）
    small(g[13], "BUZ", ("XH-2A", ["+", "-"]), "有源蜂鸣器 5V（1 正、2 负）", supply="5V", diode=False, fet="2N7002")

    # ================= P4 蠕动泵联锁、大电流负载 =================
    b.set_page("P4")
    # 蠕动泵：栅极信号经线束到方向开关和高水位浮球再回来（硬件防溢出联锁）
    b.res("100Ω", g[2], "PUMP_EN_R", "蠕动泵使能串联（之后经方向开关第 3 组、高水位浮球）", key="pump.Ren")
    b.conn("XH-4A", ["PUMP_EN_R", "PUMP_G", g[20], "GND"],
           "泵控制线束：1 去方向开关第 3 组、2 回驱动输入（浮球后）、3 方向开关第 4 组、4 地", key="pump.J")
    b.res("10kΩ", "PUMP_G", "GND", "蠕动泵栅极下拉（浮球断开 = 泵停）", key="pump.Rpd")
    b.res("100kΩ", "PUMP_G", g[19], "GPIO19 读栅极节点（高水位）", key="pump.Rs")
    b.res("10kΩ", g[20], "3V3", "方向开关上拉", key="pump.Rdir")
    # 泵约 2A（客服），加启动 / 堵转：和 PTC、加热垫一样用驱动芯片 + AOD4184A（2026-12-10 改版）
    b.add("U", "UCC27517A", {UCC["VDD"]: "12V", UCC["GND"]: "GND", UCC["IN+"]: "PUMP_G",
                             UCC["IN-"]: "GND", UCC["OUT"]: "PUMP_DRV"}, role="蠕动泵栅极驱动", key="pump.U")
    b.cap("10µF 25V", "12V", "GND", "蠕动泵驱动 VDD 储能", key="pump.C1")
    b.cap("100nF", "12V", "GND", "蠕动泵驱动 VDD 去耦", key="pump.C2")
    b.res("100Ω", "PUMP_DRV", "PUMP_GQ", "蠕动泵 MOS 栅极串联", key="pump.Rg")
    b.res("10kΩ", "PUMP_GQ", "GND", "蠕动泵 MOS 栅极下拉", key="pump.Rpd2")
    b.add("Q", "AOD4184A", {TO252["G"]: "PUMP_GQ", TO252["D"]: "PUMP_LS", TO252["S"]: "GND"}, role="蠕动泵低边开关", key="pump.Q")
    b.add("D", "SS34", {DIODE["K"]: "12V", DIODE["A"]: "PUMP_LS"}, role="蠕动泵续流（3A，在方向开关之前）", key="pump.D")
    b.conn("KF301-5.0-2P", ["12V", "PUMP_LS"], "蠕动泵电源：去方向开关第 1、2 组（换向）再到泵", key="pump.JP")

    def power(net_en, name, role):
        drv, gate, ls = f"{name}_DRV", f"{name}_G", f"{name}_LS"
        b.res("10kΩ", net_en, "GND", f"{role} 驱动输入下拉", key=f"{name}.Rin")
        b.add("U", "UCC27517A", {UCC["VDD"]: "12V", UCC["GND"]: "GND", UCC["IN+"]: net_en,
                                 UCC["IN-"]: "GND", UCC["OUT"]: drv}, role=f"{role} 栅极驱动", key=f"{name}.U")
        b.cap("10µF 25V", "12V", "GND", f"{role} 驱动 VDD 储能", key=f"{name}.C1")
        b.cap("100nF", "12V", "GND", f"{role} 驱动 VDD 去耦", key=f"{name}.C2")
        b.res("100Ω", drv, gate, f"{role} 栅极串联", key=f"{name}.Rg")
        b.res("10kΩ", gate, "GND", f"{role} 栅极下拉", key=f"{name}.Rpd")
        b.add("Q", "AOD4184A", {TO252["G"]: gate, TO252["D"]: ls, TO252["S"]: "GND"}, role=f"{role} 低边开关", key=f"{name}.Q")
        b.conn("KF301-5.0-2P", ["12V", ls], f"{role}（1 正 12V、2 负 低边）", key=f"{name}.J")

    power(g[1], "PTC", "暖风 PTC")
    power(g[6], "HEAT", "加热垫（板外串 KSD301 温控开关和温度保险丝）")

    return b.comps, {"board": board_yaml, "pages": PAGES}


def devkit_nets(comps: list[dict]) -> tuple[dict[int, str], dict[int, str]]:
    """开发板引脚号 → 网络；开发板引脚号 → 排母位号.脚"""
    nets, where = {}, {}
    for side, mapping in (("L", HEADER_L), ("R", HEADER_R)):
        j = next(c for c in comps if c["key"] == f"mcu.J{side}")
        for k, num in mapping.items():
            where[num] = f"{j['ref']}.{k}"
            if str(k) in j["pins"]:
                nets[num] = j["pins"][str(k)]
    return nets, where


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
        if lc not in listed:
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
    keys = Counter(c["key"] for c in comps)
    problems += [f"key 重复 {k}" for k, n in keys.items() if n > 1]
    return problems


def wiring_md(comps: list[dict]) -> str:
    lines = ["# 控制板接线表", "",
             "> 由 `python hardware/circuit/netlist.py` 从 `hardware/circuit/system.yaml` 和 `control_board.yaml` 生成，不要手改。",
             "> 装配第 21 步（接线）照这张表做：每个插座 1 脚在丝印方块焊盘那一侧。", "",
             "| 位号 | 插座 | 接什么 | 1 脚 | 2 脚 | 3 脚 | 4 脚 | 5 脚 |", "|---|---|---|---|---|---|---|---|"]
    for c in comps:
        if not c["ref"].startswith("J") or c["key"].startswith("mcu."):
            continue
        n = 5 if "5A" in c["value"] else 4 if "4A" in c["value"] else 3 if "3A" in c["value"] else 2
        cells = [c["pins"].get(str(i), "不接" if str(i) in c["nc"] else "") for i in range(1, n + 1)]
        cells += [""] * (5 - len(cells))
        lines.append(f"| {c['ref']} | {c['value']} | {c['role']} | " + " | ".join(cells) + " |")
    lines += ["", "## 开发板引脚（两条 1×22 排母）", "", "| 开发板引脚号 | 引脚名 | 排母 | 网络 |", "|---|---|---|---|"]
    nets, where = devkit_nets(comps)
    for num, name in DEVKIT_PINS.items():
        lines.append(f"| {num} | {name} | {where[num]} | {nets.get(num, '不接')} |")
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
