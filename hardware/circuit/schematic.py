"""控制板原理图版面：按功能块摆放、块内画真实导线（第 6 步，2026-12-09 重画）

人读原理图的习惯：
- 一个功能一个框（电源输入、降压、主控、每路负载……），框上写这是什么
- 块内器件用真实导线连起来，电源 / 地用电源符号
- 只有离开这个块的信号才用网络标签（比如 GPIO 名）

输入：hardware/circuit/netlist.py 生成的器件（每个器件有 key = 功能块.角色）
      hardware/eda/control/symbols.json（嘉立创EDA 实测：每个器件 0/90/180/270 度时各引脚相对锚点的位置）
输出：hardware/circuit/schematic.json（每页：器件位置、导线、电源符号、标签、框、文字）
检查（check）：按坐标重算连通关系，必须和连接表完全一致；另外报告导线交叉、压到器件、出框等版面问题。
坐标：嘉立创EDA 原理图单位（10mil），y 向上为正；A4 图纸 0–1170 × 0–825，右下角标题栏约 x>465、y<190。
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import netlist  # noqa: E402

SYM = json.loads((ROOT / "hardware/eda/control/symbols.json").read_text(encoding="utf-8"))["parts"]
SHEET = (0, 0, 1170, 825)
TITLE_BLOCK = (465, 0, 1170, 190)
CHAR_W = 4.6          # 标签文字每个字符大约宽 4.6 个单位（看导出图量的）
TEXT_H = 8

POWER_ROT = {"up": 0, "left": 90, "down": 180, "right": 270}
GROUND_ROT = {"down": 0, "right": 90, "up": 180, "left": 270}
DIRS = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}


def ceil10(v: float) -> int:
    return int(math.ceil(v / 10.0) * 10)


class Drawer:
    def __init__(self, comps: list[dict]):
        self.by_key = {c["key"]: c for c in comps}
        self.pages: dict[str, dict] = defaultdict(lambda: {"parts": [], "wires": [], "flags": [],
                                                           "labels": [], "rects": [], "texts": []})
        self.page = None
        self.wire_nets: dict[str, list] = {}

    # ---- 器件 ----
    def place(self, key: str, xy, rot: int = 0, mirror: bool = False):
        c = self.by_key[key]
        assert not (mirror and rot), "镜像只和 0 度一起用"
        c.update(x=xy[0], y=xy[1], rot=rot, mirror=mirror, page=self.page)
        self.pages[self.page]["parts"].append(c["key"])

    def _sym(self, c):
        s = SYM[c["lcsc"]][str(c["rot"])]
        pins = {k: (v[0], v[1]) for k, v in s["pins"].items()}
        x0, y0, x1, y1 = s["body"]
        if c["mirror"]:
            pins = {k: (-v[0], v[1]) for k, v in pins.items()}
            x0, x1 = -x1, -x0
        return pins, (x0, y0, x1, y1)

    def pin(self, key: str, num) -> tuple:
        c = self.by_key[key]
        pins, _ = self._sym(c)
        dx, dy = pins[str(num)]
        return (c["x"] + dx, c["y"] + dy)

    def body(self, c) -> tuple:
        _, (x0, y0, x1, y1) = self._sym(c)
        return (c["x"] + x0, c["y"] + y0, c["x"] + x1, c["y"] + y1)

    # ---- 连线 ----
    def _pt(self, p):
        if isinstance(p, str):
            key, num = p.rsplit(":", 1)
            return self.pin(key, num)
        return tuple(p)

    def wire(self, *pts):
        """折线；相邻两点不在一条水平 / 竖直线上时，自动先横后竖加拐点"""
        P = [self._pt(p) for p in pts]
        out = [P[0]]
        for a, b in zip(P, P[1:]):
            if a[0] != b[0] and a[1] != b[1]:
                out.append((b[0], a[1]))
            out.append(b)
        self.pages[self.page]["wires"].append([list(p) for p in out])
        return out[-1]

    def pwr(self, p, net: str, d: str = "up", L: int = 10):
        """引出一小段导线，末端放电源 / 地符号（朝 d 方向）"""
        a = self._pt(p)
        ux, uy = DIRS[d]
        end = (a[0] + ux * L, a[1] + uy * L)
        self.wire(a, end)
        if net == "GND":
            self.pages[self.page]["flags"].append({"type": "Ground", "net": net, "x": end[0], "y": end[1], "rot": GROUND_ROT[d]})
        else:
            self.pages[self.page]["flags"].append({"type": "Power", "net": net, "x": end[0], "y": end[1], "rot": POWER_ROT[d]})

    def lab(self, p, net: str | None = None, d: str = "right", L: int | None = None):
        """引出一段导线，末端放网络标签（文字总是水平、从锚点往右写）。
        朝左引出时导线要比文字长，文字才压在导线上而不是压到引脚上"""
        a = self._pt(p)
        if net is None:
            key, num = p.rsplit(":", 1)
            net = self.by_key[key]["pins"][num]
        if L is None:
            L = max(20, ceil10(10 + CHAR_W * len(net))) if d == "left" else 20
        ux, uy = DIRS[d]
        end = (a[0] + ux * L, a[1] + uy * L)
        self.wire(a, end)
        self.pages[self.page]["labels"].append({"net": net, "x": end[0], "y": end[1]})

    def block(self, ox, oy, w, h, title):
        self.pages[self.page]["rects"].append({"x": ox, "y": oy - h, "w": w, "h": h})
        self.pages[self.page]["texts"].append({"text": title, "x": ox + 8, "y": oy - 16})
        return lambda x, y: (ox + x, oy + y)


# ======================================================================
#  各功能块（局部坐标：块左上角为原点，往下 y 为负）
# ======================================================================

def lowside(d: Drawer, name: str, L, *, supply: str, diode: bool, tach: bool):
    """一路低边开关：GPIO → 100Ω → MOSFET 栅极（10k 下拉），漏极接负载负端，续流二极管跨在负载两端"""
    k = lambda r: f"{name}.{r}"
    d.place(k("Rg"), L(90, -160))
    d.place(k("Rpd"), L(130, -195), rot=270)
    d.place(k("Q"), L(170, -160))
    d.place(k("J"), L(320, -75))
    d.lab(f"{k('Rg')}:1", d="left")
    d.wire(f"{k('Rg')}:2", L(130, -160))
    d.wire(L(130, -160), f"{k('Q')}:1")
    d.wire(f"{k('Rpd')}:1", L(130, -160))
    d.pwr(f"{k('Rpd')}:2", "GND", "down")
    d.pwr(f"{k('Q')}:2", "GND", "down")
    j1, j2 = d.pin(k("J"), 1), d.pin(k("J"), 2)
    if diode:
        d.place(k("D"), L(220, -90), rot=270)
        d.wire(f"{k('Q')}:3", L(170, -110), f"{k('D')}:2")
        d.wire(f"{k('D')}:2", L(260, -110), (L(260, 0)[0], j2[1]), j2)
        d.pwr(f"{k('D')}:1", supply, "up")
    else:
        d.wire(f"{k('Q')}:3", L(170, -110), L(260, -110), (L(260, 0)[0], j2[1]), j2)
    d.wire(j1, L(280, 0)[0:1] + (j1[1],))
    d.pwr((L(280, 0)[0], j1[1]), supply, "up")
    if tach:
        j3 = d.pin(k("J"), 3)
        d.place(k("Rpu"), L(330, -190), rot=90)
        d.wire(j3, (L(280, 0)[0], j3[1]), L(280, -210))
        d.wire(L(280, -210), f"{k('Rpu')}:1")
        d.pwr(f"{k('Rpu')}:2", "3V3", "up")
        d.lab(L(280, -210), d.by_key[k("J")]["pins"]["3"], d="down", L=25)


def fan_pwm(d: Drawer, name: str, L):
    """4 线 PWM 风扇：12V、地常通（插座 1、2 脚标签）；GPIO → 100Ω → AO3400A 开漏拉 PWM（4 脚）；
    转速（3 脚）→ 肖特基 → 上拉 + 网络标签"""
    k = lambda r: f"{name}.{r}"
    d.place(k("Rg"), L(90, -160))
    d.place(k("Rpd"), L(130, -195), rot=270)
    d.place(k("Q"), L(170, -160))
    d.place(k("J"), L(320, -75))
    d.place(k("D"), L(280, -140), rot=270)
    d.place(k("Rpu"), L(330, -190), rot=90)
    d.lab(f"{k('Rg')}:1", d="left")
    d.wire(f"{k('Rg')}:2", L(130, -160))
    d.wire(L(130, -160), f"{k('Q')}:1")
    d.wire(f"{k('Rpd')}:1", L(130, -160))
    d.pwr(f"{k('Rpd')}:2", "GND", "down")
    d.pwr(f"{k('Q')}:2", "GND", "down")
    d.lab(f"{k('J')}:1", d="left")
    d.lab(f"{k('J')}:2", d="left")
    # 插座 3 脚 = 转速 Sense、4 脚 = 调速 Control（和风扇线同序，2026-12-12 人定）
    jt, jp = d.pin(k("J"), 3), d.pin(k("J"), 4)
    d.wire(f"{k('Q')}:3", L(170, -110), L(250, -110), (L(250, 0)[0], jp[1]), jp)
    d.lab(f"{k('J')}:3", d="left")      # 转速线用网络标签连到二极管，免得和调速线交叉
    d.lab(f"{k('D')}:1", d="right")
    d.wire(f"{k('D')}:2", L(280, -210), f"{k('Rpu')}:1")
    d.pwr(f"{k('Rpu')}:2", "3V3", "up")
    d.lab(L(280, -210), d.by_key[k("D")]["pins"]["2"], d="down", L=25)


def gate_driver(d: Drawer, name: str, L):
    """大电流通道：GPIO → UCC27517A（IN+ 10k 下拉，VDD 12V 去耦）→ 100Ω → AOD4184A（栅极 10k 下拉）"""
    k = lambda r: f"{name}.{r}"
    d.place(k("U"), L(200, -140))
    d.place(k("C1"), L(60, -90), rot=270)
    d.place(k("C2"), L(100, -90), rot=270)
    d.place(k("Rin"), L(110, -215), rot=270)
    d.place(k("Rg"), L(290, -135))
    d.place(k("Rpd"), L(340, -155), rot=270)
    d.place(k("Q"), L(375, -135))
    d.place(k("J"), L(510, -90))
    # 驱动芯片电源
    d.wire(f"{k('U')}:1", L(145, -130), L(145, -70))
    d.wire(L(145, -70), f"{k('C2')}:1")
    d.wire(f"{k('C2')}:1", f"{k('C1')}:1")
    d.pwr(L(145, -70), "12V", "up")
    d.pwr(f"{k('C1')}:2", "GND", "down")
    d.pwr(f"{k('C2')}:2", "GND", "down")
    d.wire(f"{k('U')}:2", L(130, -140))
    d.pwr(L(130, -140), "GND", "down")
    d.wire(f"{k('U')}:4", L(250, -145))
    d.pwr(L(250, -145), "GND", "down")
    # 输入
    d.wire(f"{k('U')}:3", L(155, -150), L(155, -195), f"{k('Rin')}:1")
    d.pwr(f"{k('Rin')}:2", "GND", "down")
    d.lab(f"{k('Rin')}:1", d="left")
    # 输出 → 栅极
    d.wire(f"{k('U')}:5", f"{k('Rg')}:1")
    d.wire(f"{k('Rg')}:2", L(340, -135))
    d.wire(L(340, -135), f"{k('Q')}:1")
    d.pwr(f"{k('Rpd')}:2", "GND", "down")
    d.pwr(f"{k('Q')}:3", "GND", "down")
    j1, j2 = d.pin(k("J"), 1), d.pin(k("J"), 2)
    d.wire(f"{k('Q')}:2", (d.pin(k("Q"), 2)[0], j2[1]), j2)
    d.wire(j1, (j1[0] - 20, j1[1]))
    d.pwr((j1[0] - 20, j1[1]), "12V", "up")


def label_pins(d: Drawer, key: str, d_: str = "right"):
    c = d.by_key[key]
    for num in c["pins"]:
        d.lab(f"{key}:{num}", d=d_)


def layout(comps: list[dict]) -> Drawer:
    d = Drawer(comps)

    # ================= P1 电源、主控、屏幕 =================
    d.page = "P1"
    L = d.block(30, 795, 400, 160, "12V 电源输入（保险丝串在电源线上，板外）")
    d.place("in.J", L(50, -85), mirror=True)
    d.place("in.D", L(140, -100), rot=270)
    d.place("in.C1", L(210, -95))
    d.place("in.C2", L(270, -95))
    d.wire("in.J:1", "in.D:1")
    d.wire("in.D:1", "in.C1:1")
    d.wire("in.C1:1", "in.C2:1")
    d.wire("in.C2:1", L(330, -80))
    d.pwr(L(330, -80), "12V", "up")
    d.wire("in.J:2", L(95, -90))
    d.pwr(L(95, -90), "GND", "down")
    for k in ("in.D:2", "in.C1:2", "in.C2:2"):
        d.pwr(k, "GND", "down")

    L = d.block(30, 625, 620, 150, "5V 降压 LM2596S-5.0（12V → 5V，最大 3A）")
    d.place("buck.Cin", L(70, -80))
    d.place("buck.Cin2", L(130, -85), rot=270)
    d.place("buck.U", L(260, -85))
    d.place("buck.D", L(380, -100), rot=270)
    d.place("buck.L", L(430, -80))
    d.place("buck.Co1", L(490, -95))
    d.place("buck.Co2", L(530, -95))
    d.place("buck.C", L(580, -100), rot=270)
    d.wire("buck.Cin:1", "buck.Cin2:1")
    d.wire("buck.Cin2:1", "buck.U:1")
    d.pwr("buck.Cin:1", "12V", "up")
    d.pwr("buck.Cin:2", "GND", "down")
    d.pwr("buck.Cin2:2", "GND", "down")
    d.lab("buck.U:2", "BUCK_SW", d="left")
    d.lab("buck.U:3", "GND", d="left")
    d.lab("buck.U:4", "5V", d="left")
    d.lab("buck.U:5", "GND", d="left")
    d.pwr("buck.U:6", "GND", "down")
    d.pwr("buck.D:2", "GND", "down")
    d.wire("buck.D:1", "buck.L:1")
    d.lab("buck.D:1", "BUCK_SW", d="up")
    d.wire("buck.L:2", "buck.Co1:1")
    d.wire("buck.Co1:1", "buck.Co2:1")
    d.wire("buck.Co2:1", "buck.C:1")
    d.pwr("buck.C:1", "5V", "up")
    for c in ("buck.Co1:2", "buck.Co2:2", "buck.C:2"):
        d.pwr(c, "GND", "down")

    L = d.block(450, 795, 200, 110, "摄像头 5V")
    d.place("cam.J", L(50, -65), mirror=True)
    d.wire("cam.J:1", L(130, -60))
    d.pwr(L(130, -60), "5V", "up")
    d.wire("cam.J:2", L(100, -70))
    d.pwr(L(100, -70), "GND", "down")

    L = d.block(670, 795, 470, 110, "2.4 寸屏 SPI（横装；排线分成两个 4 针插座）")
    d.place("disp.JA", L(50, -65), mirror=True)
    d.place("disp.JB", L(260, -65), mirror=True)
    label_pins(d, "disp.JA")
    label_pins(d, "disp.JB")

    L = d.block(670, 675, 470, 170, "屏幕上电复位（10k + 1µF ≈ 10ms；不占 GPIO，固件再发软件复位命令）")
    d.place("disp.Rrst", L(150, -60), rot=90)
    d.place("disp.Crst", L(150, -105), rot=270)
    d.pwr("disp.Rrst:2", "3V3", "up")
    d.wire("disp.Rrst:1", "disp.Crst:1")
    d.pwr("disp.Crst:2", "GND", "down")
    d.lab("disp.Rrst:1", "DISP_RST")

    L = d.block(30, 465, 1110, 270, "ESP32-S3 开发板（zave 兼容板 N16R8，插在两条 1×22 排母上，两排中心距 25.4mm；引脚顺序同官方 DevKitC-1）")
    d.place("mcu.JL", L(420, -135))
    d.place("mcu.JR", L(700, -135), mirror=True)
    p1, p2 = d.pin("mcu.JL", 1), d.pin("mcu.JL", 2)
    d.wire(p1, (p1[0] - 20, p1[1]))
    d.wire(p2, (p2[0] - 20, p2[1]), (p1[0] - 20, p1[1]))
    d.pwr((p1[0] - 20, p1[1]), "3V3", "up")
    for key, side in (("mcu.JL", "left"), ("mcu.JR", "right")):
        for num in d.by_key[key]["pins"]:
            if key == "mcu.JL" and num in ("1", "2"):
                continue
            d.lab(f"{key}:{num}", d=side)

    # ================= P2 传感器和输入 =================
    d.page = "P2"
    L = d.block(30, 795, 420, 170, "箱内温湿度 AHT30（I²C0，4.7k 上拉）")
    d.place("i2c0.J", L(50, -90), mirror=True)
    d.place("i2c0.Rscl", L(170, -65), rot=90)   # 插座 3 脚 = SCL（AHT20/30 排针 VIN、GND、SCL、SDA）
    d.place("i2c0.Rsda", L(210, -65), rot=90)
    d.place("i2c0.C", L(380, -60), rot=270)
    d.lab("i2c0.J:1")
    d.lab("i2c0.J:2")
    d.wire("i2c0.J:3", L(170, -95))
    d.wire(L(170, -95), "i2c0.Rscl:1")
    d.lab(L(170, -95), "I2C0_SCL", L=130)
    d.wire("i2c0.J:4", L(210, -105))
    d.wire(L(210, -105), "i2c0.Rsda:1")
    d.lab(L(210, -105), "I2C0_SDA", L=90)
    d.wire("i2c0.Rsda:2", "i2c0.Rscl:2")
    d.pwr("i2c0.Rscl:2", "3V3", "up")
    d.pwr("i2c0.C:1", "3V3", "up")
    d.pwr("i2c0.C:2", "GND", "down")

    L = d.block(460, 795, 680, 170, "箱外温湿度 AHT30 + TVOC SGP41（I²C1，和 PCF8574 共用，4.7k 上拉）")
    d.place("i2c1.J1", L(50, -90), mirror=True)
    d.place("i2c1.J2", L(220, -90), mirror=True)
    label_pins(d, "i2c1.J1")
    label_pins(d, "i2c1.J2")
    d.place("i2c1.Rsda", L(420, -75), rot=90)
    d.place("i2c1.Rscl", L(500, -75), rot=90)
    d.place("i2c1.C", L(620, -75), rot=270)
    d.wire("i2c1.Rsda:2", "i2c1.Rscl:2")
    d.pwr("i2c1.Rscl:2", "3V3", "up")
    d.lab("i2c1.Rsda:1", d="down")
    d.lab("i2c1.Rscl:1", d="down")
    d.pwr("i2c1.C:1", "3V3", "up")
    d.pwr("i2c1.C:2", "GND", "down")

    L = d.block(30, 615, 250, 110, "CO₂ 传感器 MH-Z19C（5V 供电，串口 3.3V）")
    d.place("co2.J", L(50, -65), mirror=True)
    label_pins(d, "co2.J")

    L = d.block(290, 615, 310, 110, "水温探头 DS18B20（单总线，4.7k 上拉）")
    d.place("wt.J", L(50, -75), mirror=True)
    d.place("wt.R", L(180, -65), rot=90)
    d.lab("wt.J:1")
    d.lab("wt.J:2")
    d.wire("wt.J:3", "wt.R:1")
    d.pwr("wt.R:2", "3V3", "up")
    d.lab("wt.R:1", "WATER_TEMP", L=70)

    L = d.block(610, 615, 530, 200, "IO 扩展 PCF8574（I²C1，地址 0x20，只做输入）")
    d.place("pcf.U", L(250, -120))
    d.place("pcf.C", L(420, -100), rot=270)
    for n in (1, 2, 3):
        d.wire(f"pcf.U:{n}", (L(190, 0)[0], d.pin("pcf.U", n)[1]))
    d.wire(L(190, -80), L(190, -90))
    d.wire(L(190, -90), L(190, -100))
    d.wire(L(190, -80), L(170, -80))
    d.pages[d.page]["flags"].append({"type": "Ground", "net": "GND", "x": L(170, -80)[0], "y": L(170, -80)[1], "rot": GROUND_ROT["left"]})
    for n in (4, 5, 6):
        d.lab(f"pcf.U:{n}", d="left")
    for n in (10, 11, 12):              # P5–P7 按键（2026-12-11）
        d.lab(f"pcf.U:{n}")
    d.wire("pcf.U:8", L(190, -150))
    d.pwr(L(190, -150), "GND", "down")
    d.wire("pcf.U:16", "pcf.C:1")
    d.pwr("pcf.C:1", "3V3", "up")
    d.pwr("pcf.C:2", "GND", "down")
    d.lab("pcf.U:15")
    d.lab("pcf.U:14")

    L = d.block(30, 495, 560, 175, "低水位浮球 · 触摸电极")
    d.place("low.J", L(50, -80), mirror=True)
    d.place("low.R", L(180, -55), rot=90)
    d.wire("low.J:1", "low.R:1")
    d.pwr("low.R:2", "3V3", "up")
    d.lab("low.R:1", "WATER_LOW", L=60)
    d.wire("low.J:2", L(100, -85))
    d.pwr(L(100, -85), "GND", "down")
    d.place("touch.J", L(50, -145), mirror=True)
    d.lab("touch.J:1")

    L = d.block(30, 300, 420, 110, "按键：翻页、静音、按住说话（按下接地，10k 上拉）")
    d.place("btn.J", L(50, -60), mirror=True)
    label_pins(d, "btn.J")
    for i in (1, 2, 3):
        d.place(f"btn.R{i}", L(200 + i * 60, -60), rot=90)
        d.pwr(f"btn.R{i}:2", "3V3", "up")
        d.lab(f"btn.R{i}:1", d.by_key[f"btn.R{i}"]["pins"]["1"], d="down")

    L = d.block(610, 405, 530, 200, "漏水检测（只在读数时通电：GPIO48 拉低 → P-MOS 导通 → 模块供电）")
    d.place("leak.J", L(50, -130), mirror=True)
    d.place("leak.Q", L(250, -80), rot=180)
    d.place("leak.Rg", L(310, -60), rot=90)
    d.place("leak.R", L(180, -140), rot=90)
    d.pwr("leak.Q:2", "3V3", "up")
    d.wire("leak.Q:1", "leak.Rg:1")
    d.pwr("leak.Rg:2", "3V3", "up")
    d.lab("leak.Rg:1", "LEAK_PWR_N")
    q3 = d.pin("leak.Q", 3)
    d.wire(q3, (q3[0], d.pin("leak.R", 2)[1]), "leak.R:2", "leak.J:1")
    d.lab("leak.J:2")
    d.wire("leak.J:3", L(140, -150), L(140, -160), "leak.R:1")
    d.lab("leak.R:1", "LEAK")

    # ================= P3 小电流负载 =================
    d.page = "P3"
    chans = [("LED", "灯板 LED（12V，PWM 调光）", "12V", False, False),
             ("FANC", "循环风扇 4 线 PWM（12V 常通；转速 → GPIO39，PTC 联锁用）", "fan", None, None),
             ("FANE", "排气风扇 4 线 PWM（12V 常通；转速 → PCF8574 P2）", "fan", None, None),
             ("AIR", "气泵（12V）", "12V", True, False),
             ("VIB", "振动马达（5V，授粉）", "5V", True, False),
             ("BUZ", "有源蜂鸣器（5V，报警）", "5V", False, False)]
    for i, (name, title, supply, diode, tach) in enumerate(chans):
        ox, oy = 30 + (i % 3) * 375, 795 - (i // 3) * 260
        L = d.block(ox, oy, 360, 250, title)
        if supply == "fan":
            fan_pwm(d, name, L)
        else:
            lowside(d, name, L, supply=supply, diode=diode, tach=tach)

    # ================= P4 蠕动泵联锁、大电流负载 =================
    d.page = "P4"
    L = d.block(30, 795, 940, 240, "蠕动泵：驱动信号经方向开关和高水位浮球（硬件防溢出）→ UCC27517A + AOD4184A")
    d.place("pump.J", L(60, -100), mirror=True)
    d.place("pump.Ren", L(170, -50), rot=180)
    d.place("pump.Rpd", L(200, -115), rot=270)
    d.place("pump.Rs", L(300, -95))
    d.place("pump.Rdir", L(190, -200))
    d.place("pump.U", L(560, -140))
    d.place("pump.C1", L(420, -90), rot=270)
    d.place("pump.C2", L(460, -90), rot=270)
    d.place("pump.Rg", L(650, -135))
    d.place("pump.Rpd2", L(700, -155), rot=270)
    d.place("pump.Q", L(735, -135))
    d.place("pump.D", L(800, -95), rot=270)
    d.place("pump.JP", L(880, -110))
    d.wire("pump.J:1", L(100, -85), L(100, -50), "pump.Ren:2")
    d.lab("pump.Ren:1", "PUMP_EN")
    d.wire("pump.J:2", L(200, -95))
    d.pwr("pump.Rpd:2", "GND", "down")
    d.wire(L(200, -95), L(260, -95))
    d.wire(L(260, -95), "pump.Rs:1")
    d.lab("pump.Rs:2", "WATER_HIGH")
    d.wire(L(260, -95), L(260, -195), L(515, -195), L(515, -150), "pump.U:3")
    # 驱动芯片电源（同 gate_driver）
    d.wire("pump.U:1", L(505, -130), L(505, -70))
    d.wire(L(505, -70), "pump.C2:1")
    d.wire("pump.C2:1", "pump.C1:1")
    d.pwr(L(505, -70), "12V", "up")
    d.pwr("pump.C1:2", "GND", "down")
    d.pwr("pump.C2:2", "GND", "down")
    d.wire("pump.U:2", L(490, -140))
    d.pwr(L(490, -140), "GND", "down")
    d.wire("pump.U:4", L(610, -145))
    d.pwr(L(610, -145), "GND", "down")
    d.wire("pump.U:5", "pump.Rg:1")
    d.wire("pump.Rg:2", L(700, -135))
    d.wire(L(700, -135), "pump.Q:1")
    d.pwr("pump.Rpd2:2", "GND", "down")
    d.pwr("pump.Q:3", "GND", "down")
    d.wire("pump.Q:2", "pump.D:2")
    d.wire("pump.D:2", "pump.JP:2")
    d.pwr("pump.D:1", "12V", "up")
    j1 = d.pin("pump.JP", 1)
    d.wire(j1, (j1[0] - 20, j1[1]))
    d.pwr((j1[0] - 20, j1[1]), "12V", "up")
    d.wire("pump.J:3", L(150, -105), L(150, -200))
    d.wire(L(150, -200), "pump.Rdir:1")
    d.pwr("pump.Rdir:2", "3V3", "up")
    d.lab(L(150, -200), "PUMP_DIR", d="left")
    d.wire("pump.J:4", L(95, -115))
    d.pwr(L(95, -115), "GND", "down")


    L = d.block(30, 545, 550, 270, "暖风 PTC（约 4A，启动约 8A）：UCC27517A 驱动 + AOD4184A")
    gate_driver(d, "PTC", L)
    L = d.block(600, 545, 540, 270, "加热垫（约 2.5A，板外串 KSD301 温控开关）：UCC27517A 驱动 + AOD4184A")
    gate_driver(d, "HEAT", L)
    return d


# ======================================================================
#  检查：按坐标重算连通关系
# ======================================================================

def _on_segment_interior(p, a, b) -> bool:
    if a[0] == b[0] == p[0]:
        return min(a[1], b[1]) < p[1] < max(a[1], b[1])
    if a[1] == b[1] == p[1]:
        return min(a[0], b[0]) < p[0] < max(a[0], b[0])
    return False


def _cross(s1, s2):
    """一横一竖的两段在内部相交（端点不算）→ 交点"""
    (a, b), (c, e) = s1, s2
    if a[1] == b[1] and c[0] == e[0]:
        h, v = (a, b), (c, e)
    elif a[0] == b[0] and c[1] == e[1]:
        h, v = (c, e), (a, b)
    else:
        return None
    x, y = v[0][0], h[0][1]
    if min(h[0][0], h[1][0]) < x < max(h[0][0], h[1][0]) and min(v[0][1], v[1][1]) < y < max(v[0][1], v[1][1]):
        return (x, y)
    return None


def _overlap(r1, r2, m=0.0) -> bool:
    return r1[0] < r2[2] - m and r2[0] < r1[2] - m and r1[1] < r2[3] - m and r2[1] < r1[3] - m


def check(d: Drawer, comps: list[dict]) -> tuple[list[str], list[str]]:
    errors, warns = [], []
    for c in comps:
        if "x" not in c:
            errors.append(f"{c['ref']}（{c['key']}）没有摆放")
    if errors:
        return errors, warns
    for page, P in d.pages.items():
        parent = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            parent[find(a)] = find(b)

        pin_at = defaultdict(list)
        pcomps = [c for c in comps if c["page"] == page]
        for c in pcomps:
            pins, _ = d._sym(c)
            for num, (dx, dy) in pins.items():
                pt = (c["x"] + dx, c["y"] + dy)
                pin_at[pt].append((c["ref"], num))
                union(("P", c["ref"], num), ("C",) + pt)
        segs = []
        ends = defaultdict(int)
        for w in P["wires"]:
            pts = [tuple(p) for p in w]
            for a, b in zip(pts, pts[1:]):
                if a == b:
                    errors.append(f"{page} 导线有长度为 0 的一段 {a}（嘉立创EDA 不接受）")
                    continue
                if a[0] != b[0] and a[1] != b[1]:
                    errors.append(f"{page} 斜线 {a}→{b}")
                union(("C",) + a, ("C",) + b)
                segs.append((a, b))
            ends[pts[0]] += 1
            ends[pts[-1]] += 1
        named = defaultdict(list)
        for f in P["flags"] + P["labels"]:
            pt = (f["x"], f["y"])
            union(("C",) + pt, ("N", f["net"]))
            named[pt].append(f["net"])
        # 所有坐标点（引脚、导线顶点、符号）都不能落在别的导线中间
        vertices = set(pin_at) | {tuple(p) for w in P["wires"] for p in w} | set(named)
        for (a, b) in segs:
            for p in vertices:
                if _on_segment_interior(p, a, b):
                    errors.append(f"{page} 点 {p} 落在导线 {a}→{b} 中间（应断开成两段）")
        for i, s1 in enumerate(segs):
            for s2 in segs[i + 1:]:
                x = _cross(s1, s2)
                if x and find(("C",) + s1[0]) == find(("C",) + s2[0]):
                    errors.append(f"{page} 同网络导线在 {x} 交叉但没连")
                elif x:
                    warns.append(f"{page} 导线交叉 {x}")
        # 悬空导线端点
        for pt, n in ends.items():
            if n == 1 and pt not in pin_at and pt not in named:
                deg = sum(1 for w in P["wires"] for q in w[1:-1] if tuple(q) == pt)
                if not deg:
                    errors.append(f"{page} 导线端点 {pt} 悬空")
        # 连通关系 = 连接表
        for c in pcomps:
            for num in c["pins"]:
                pass
        nets = defaultdict(set)
        for c in pcomps:
            for num, net in c["pins"].items():
                nets[net].add(find(("P", c["ref"], num)))
            for num in c["nc"]:
                pt = d.pin(c["key"], num)
                if ends.get(pt) or len(pin_at[pt]) > 1 or pt in named:
                    errors.append(f"{page} {c['ref']}.{num} 标了不连接，却接了东西")
            pins, _ = d._sym(c)
            for num in pins:
                if num not in c["pins"] and num not in c["nc"]:
                    errors.append(f"{c['ref']}.{num} 没接也没标不连接")
        root_net = {}
        for net, roots in nets.items():
            if ("N", net) in parent:
                roots = roots | {find(("N", net))}
            if len(roots) > 1:
                errors.append(f"{page} 网络 {net} 断成 {len(roots)} 段")
            for r in roots:
                if r in root_net and root_net[r] != net:
                    errors.append(f"{page} 网络 {net} 和 {root_net[r]} 连在一起了")
                root_net[r] = net
        d.wire_nets[page] = [root_net.get(find(("C",) + tuple(w[0]))) for w in P["wires"]]
        for i, net in enumerate(d.wire_nets[page]):
            if net is None:
                errors.append(f"{page} 导线 {P['wires'][i][0]}… 不属于任何网络")
        for pt, ns in named.items():
            r = find(("C",) + pt)
            if r in root_net and root_net[r] not in ns:
                errors.append(f"{page} 标签 / 符号 {ns} 接到了网络 {root_net[r]}")
            if len(set(ns)) > 1:
                errors.append(f"{page} {pt} 同时有 {ns}")
        # ---- 版面 ----
        bodies = [(c["ref"], d.body(c)) for c in pcomps]
        for i, (r1, b1) in enumerate(bodies):
            for r2, b2 in bodies[i + 1:]:
                if _overlap(b1, b2, 1):
                    warns.append(f"{page} {r1} 和 {r2} 重叠")
        for (a, b) in segs:
            seg_box = (min(a[0], b[0]) - 0.5, min(a[1], b[1]) - 0.5, max(a[0], b[0]) + 0.5, max(a[1], b[1]) + 0.5)
            for r, bb in bodies:
                if _overlap(seg_box, bb, 2):
                    warns.append(f"{page} 导线 {a}→{b} 穿过 {r}")
        label_boxes = [(lb["net"], (lb["x"], lb["y"], lb["x"] + CHAR_W * len(lb["net"]), lb["y"] + TEXT_H)) for lb in P["labels"]]
        for i, (n1, b1) in enumerate(label_boxes):
            for r, bb in bodies:
                if _overlap(b1, bb, 1):
                    warns.append(f"{page} 标签 {n1} 压到 {r}")
            for n2, b2 in label_boxes[i + 1:]:
                if _overlap(b1, b2, 0.5):
                    warns.append(f"{page} 标签 {n1} 和 {n2} 重叠")
        rects = [(r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"]) for r in P["rects"]]
        for rr in rects:
            if not (SHEET[0] + 20 <= rr[0] and rr[2] <= SHEET[2] - 20 and SHEET[1] + 20 <= rr[1] and rr[3] <= SHEET[3] - 20):
                errors.append(f"{page} 框 {rr} 出了图纸")
            if _overlap(rr, TITLE_BLOCK):
                errors.append(f"{page} 框 {rr} 压到标题栏")
        for i, r1 in enumerate(rects):
            for r2 in rects[i + 1:]:
                if _overlap(r1, r2):
                    errors.append(f"{page} 框 {r1} 和 {r2} 重叠")
        things = [(f"器件 {r}", bb) for r, bb in bodies] + [(f"标签 {n}", bb) for n, bb in label_boxes] + \
                 [(f"导线点 {tuple(p)}", (p[0], p[1], p[0], p[1])) for w in P["wires"] for p in w]
        for name, bb in things:
            if not any(rr[0] <= bb[0] and bb[2] <= rr[2] and rr[1] <= bb[1] and bb[3] <= rr[3] for rr in rects):
                warns.append(f"{page} {name} 不在任何框里")
    return errors, warns


def to_json(d: Drawer, comps: list[dict]) -> dict:
    pages = {}
    for page, P in d.pages.items():
        parts = []
        for key in P["parts"]:
            c = d.by_key[key]
            pins, _ = d._sym(c)
            parts.append({"ref": c["ref"], "key": key, "lcsc": c["lcsc"], "x": c["x"], "y": c["y"],
                          "rot": c["rot"], "mirror": c["mirror"], "nc": c["nc"],
                          "pins": {n: [c["x"] + v[0], c["y"] + v[1]] for n, v in pins.items()}})
        pages[page] = {"title": netlist.PAGES[page], "parts": parts,
                       "wires": [{"net": n, "pts": w} for n, w in zip(d.wire_nets[page], P["wires"])], "flags": P["flags"],
                       "labels": P["labels"], "rects": P["rects"], "texts": P["texts"]}
    return pages


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    comps, _ = netlist.build()
    d = layout(comps)
    errors, warns = check(d, comps)
    if "--check" not in sys.argv and not errors:
        (HERE / "schematic.json").write_text(json.dumps(to_json(d, comps), ensure_ascii=False, indent=1), encoding="utf-8")
    n_w = sum(len(P["wires"]) for P in d.pages.values())
    print(f"原理图版面：{len(comps)} 个器件、{n_w} 段导线；错误 {len(errors)} 个，提醒 {len(warns)} 个")
    for e in errors:
        print("  ✗", e)
    for w in warns:
        print("  ·", w)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
