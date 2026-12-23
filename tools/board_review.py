"""生成控制板人工检查稿 docs/board-review.md（给人一页一页对着看、打勾用）。

数据全部来自设计文件，不手写：
  hardware/circuit/system.yaml   引脚分配、IO 扩展、联锁、安全
  hardware/circuit/netlist.json  器件、插座每个脚接什么（python hardware/circuit/netlist.py 生成）
  hardware/circuit/pcb.py        插座在板上的丝印名字
  hardware/eda/control/results/  EDA 检查结果（DRC、飞线、网表对比）

运行：python tools/board_review.py [--check]（--check：只检查文件是否最新）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hardware" / "circuit"))
import pcb  # noqa: E402  插座丝印名字 LABELS

OUT = ROOT / "docs" / "board-review.md"

# 每类插座：人到货 / 接线时要核对的事（按插座 key 前缀）
CHECK_HINTS = {
    "in.J": "电源线红 = 12V 接 1 脚；保险丝在电源线上（板外）",
    "cam.J": "Type-C 公头 2 芯线：红 5V、黑地，量一次再插摄像头板",
    "disp.JA": "和屏幕排针同序：插座 1–4 脚 = 屏幕 1 GND、2 VCC、3 SCL、4 SDA，1 对 1 接",
    "disp.JB": "插座 1–4 脚 = 屏幕 5 RES、6 DC、7 CS、8 BL，1 对 1 接；RST 不接 GPIO（上电 RC 复位）",
    "co2.J": "传感器 RX → 插座 3 脚（GPIO17 发），传感器 TX → 插座 4 脚（GPIO18 收）",
    "i2c0.J": "和 AHT20/30 模块排针同序：VIN、GND、SCL、SDA，1 对 1 接",
    "i2c1.J1": "同上（箱外 AHT20/30）",
    "i2c1.J2": "和 SGP41 模块排针同序：VIN、GND、SCL、SDA，1 对 1 接",
    "wt.J": "DS18B20 红 3V3、黑地、黄数据",
    "low.J": "低水位浮球用**常开**款：用手托起浮球，万用表量导通",
    "leak.J": "漏水模块 VCC / GND / DO（数字输出）",
    "touch.J": "只接 1 脚，一根 316 不锈钢丝",
    "btn.J": "三个按键另一端都接 4 脚（地）",
    "LED.J": "灯板 + 接 1 脚（12V）",
    "FANC.J": "风扇线序按利民说明书核对：地、12V、PWM、转速",
    "FANE.J": "同上",
    "AIR.J": "气泵 + 接 1 脚",
    "VIB.J": "振动马达 + 接 1 脚（5V）",
    "BUZ.J": "两针有源蜂鸣器：+ 接 1 脚（5V）、− 接 2 脚。三针模块（板上自带三极管）：VCC 接 1 脚、GND 接 2 脚；I/O 看触发方式——高电平触发接 VCC，低电平触发接 GND（模块的 GND 就是 2 脚）。到货先看商品页或模块丝印，再用 5V 试一下",
    "pump.J": "方向开关 + 高水位浮球（**常闭**款）线束，按 docs/wiring.md",
    "pump.JP": "泵电源经方向开关第 1、2 组换向",
    "PTC.J": "PTC 发热片，另串温度保险丝",
    "HEAT.J": "加热垫，板外串 KSD301 温控开关和温度保险丝",
}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    system = yaml.safe_load((ROOT / "hardware/circuit/system.yaml").read_text(encoding="utf-8"))
    net = json.loads((ROOT / "hardware/circuit/netlist.json").read_text(encoding="utf-8"))
    comps = net["components"]
    res = ROOT / "hardware/eda/control/results"
    chk = json.loads((res / "pcb_check.json").read_text(encoding="utf-8")).get("summary", {}) if (res / "pcb_check.json").exists() else {}

    L = ["# 控制板人工检查稿", "",
         "> 由 `python tools/board_review.py` 从设计文件生成，不要手改。改了设计就重新生成，表格永远和板子一致。",
         "> 用法：对着原理图、PCB 预览和这几张表，一行一行核对，核对完在方框里打勾（`[ ]` → `[x]`）。", ""]

    # ---- 0. 概况 ----
    n_parts = len(comps)
    n_conn = sum(1 for c in comps if c["ref"].startswith("J") and not c["key"].startswith("mcu."))
    L += ["## 0. 概况", "",
          f"- 器件 {n_parts} 个，网络 {len(net['nets'])} 个，外接插座 {n_conn} 个（另有两条 1×22 排母插 ESP32 开发板）",
          f"- 图页：" + "；".join(f"{k} {v}" for k, v in net["pages"].items())]
    if chk:
        L.append(f"- EDA 检查（上一次跑）：DRC {chk.get('drc')} 个错误，飞线 {chk.get('ratlines')} 条，"
                 f"未布通网络 {len(chk.get('unroutedNets', []))} 个，网表和设计不一致 {len(chk.get('netlistDiff', []))} 处；"
                 f"走线 {chk.get('tracks')} 段、过孔 {chk.get('vias')} 个")
    L += ["- 预览图：[PCB 顶层](pcb_v3_top.png)、[PCB 底层](pcb_v3_bottom.png)；原理图 [P1](schematic_v3_P1.png) [P2](schematic_v3_P2.png) [P3](schematic_v3_P3.png) [P4](schematic_v3_P4.png)（底层丝印印着每个插座的用途）", ""]

    # ---- 1. ESP32 引脚 ----
    L += ["## 1. ESP32-S3 引脚（按 GPIO 号）", "",
          "核对：每个功能接的 GPIO 对不对、有没有用到不该用的脚（启动配置 0/3/45/46、串口 43/44、PSRAM 33–37、Flash 26–32）。", "",
          "| 核对 | GPIO | 网络名 | 接到哪里 | 备注 |", "|---|---|---|---|---|"]
    for p in sorted(system["pins"], key=lambda p: p["gpio"]):
        L.append(f"| [ ] | {p['gpio']} | {p['net']} | {p['to']} | {p.get('note', '')} |")
    used = {p["gpio"] for p in system["pins"]}
    free = [g for g in list(range(1, 22)) + list(range(38, 49)) if g not in used and g not in (43, 44, 45, 46)]
    L += ["", f"没用的 GPIO（不含启动配置、串口、PSRAM、Flash）：{', '.join(map(str, free)) or '无'}", ""]

    # ---- 2. PCF8574 ----
    L += ["## 2. IO 扩展 PCF8574（I²C1，地址 0x20）", "",
          "上电所有口都是高电平，所以只接输入（按下 / 断开 = 低电平），不控制任何负载。", "",
          "| 核对 | 口 | 网络名 | 接到哪里 | 备注 |", "|---|---|---|---|---|"]
    for e in system["expander_pins"]:
        L.append(f"| [ ] | {e['port']} | {e['net']} | {e['to']} | {e.get('note', '')} |")
    L.append("")

    # ---- 3. 插座 ----
    L += ["## 3. 板上插座（按位号）", "",
          "“丝印”是印在板子**底面**的名字；1 脚在丝印方块焊盘那一侧。“到货 / 接线时核对”是最容易接错的地方。", "",
          "| 核对 | 位号 | 丝印 | 类型 | 1 脚 | 2 脚 | 3 脚 | 4 脚 | 接什么 | 到货 / 接线时核对 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for c in comps:
        if not c["ref"].startswith("J") or c["key"].startswith("mcu."):
            continue
        n = 4 if "4A" in c["value"] else 3 if "3A" in c["value"] else 2
        cells = [c["pins"].get(str(i), "不接" if str(i) in c["nc"] else "") for i in range(1, n + 1)]
        cells += [""] * (4 - len(cells))
        L.append(f"| [ ] | {c['ref']} | {pcb.LABELS.get(c['key'], '')} | {c['value']} | " + " | ".join(cells)
                 + f" | {c['role']} | {CHECK_HINTS.get(c['key'], '')} |")
    L.append("")

    # ---- 4. 电源 ----
    sup = system["board"]["supply"]
    L += ["## 4. 电源", "", f"- 输入：{sup['input']['voltage']}，{sup['input']['source']}"]
    for r in sup["rails"]:
        L.append(f"- **{r['name']}**：{r.get('from', '输入')}；给 {('、'.join(r['used_by']))}")
    b = system["power_budget_w"]
    L += [f"- 功率：最坏全开 {b['worst_case_total']}W（超过电源，固件限功率），冬夜实际峰值约 {b['realistic_peak']}W；{b['supply_choice']}",
          "- [ ] 5V 降压按数据手册布局（输入电容、续流二极管、电感、输出电容紧挨芯片）", ""]

    # ---- 5. 安全 ----
    pi = system["pump_interlock"]
    L += ["## 5. 安全（硬件层不依赖程序）", "",
          f"- [ ] **蠕动泵防溢出联锁**：{pi['path']}。{pi['why']}"]
    for s in system["safety"]:
        L.append(f"- [ ] {s}")
    L += ["", "固件层（写程序时逐条实现）："]
    for s in system["firmware_safety"]:
        L.append(f"- [ ] {s}")
    L.append("")

    # ---- 6. 板子本身 ----
    L += ["## 6. PCB 本身（看预览图）", "",
          "- [ ] ESP32 天线下方（开发板天线那一头）顶层、底层都没有铜、没有走线",
          "- [ ] 12V 母线、PTC / 加热垫 / 泵的大电流线是粗线（2.5mm 左右），不是细线",
          "- [ ] 插座都在板边、开口朝外，线不用从板子上方绕",
          "- [ ] 4 个安装孔在四角（离板边 4mm），和巴士托板 carrier 上的 4 个 M3 螺丝柱对得上（cad/parts/bus.py 按 hardware/circuit/pcb.py 的孔位画）",
          "- [ ] 底层丝印的插座名字能看清，不压在焊盘或过孔上", ""]

    text = "\n".join(L) + "\n"
    if "--check" in sys.argv:
        ok = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("docs/board-review.md 是最新的" if ok else "❌ docs/board-review.md 已过期：运行 python tools/board_review.py")
        return 0 if ok else 1
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"写出 {OUT.relative_to(ROOT)}：{len(L)} 行")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
