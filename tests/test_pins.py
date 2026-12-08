"""案例：ESP32-S3 引脚分配没有冲突，也没有占用启动、串口、PSRAM 引脚。"""
from collections import Counter
from pathlib import Path

import yaml

SYSTEM = yaml.safe_load((Path(__file__).resolve().parent.parent / "hardware/circuit/system.yaml")
                        .read_text(encoding="utf-8"))
PINS = SYSTEM["pins"]
RESERVED = {0, 3, 45, 46, 43, 44, 33, 34, 35, 36, 37} | set(range(26, 33))  # 启动配置、串口 0、八线 PSRAM（数据手册 v2.2 §2.3.5）、Flash
INPUT_ONLY_OK_ON_USB = {"WATER_HIGH", "PUMP_DIR"}   # GPIO19/20 只允许接这些输入（程序走 UART 口下载）


def test_no_duplicate_gpio():
    dup = [g for g, c in Counter(p["gpio"] for p in PINS).items() if c > 1]
    assert not dup


def test_no_reserved_gpio():
    assert not [p for p in PINS if p["gpio"] in RESERVED]


def test_usb_pins_only_used_as_inputs():
    on_usb = [p for p in PINS if p["gpio"] in (19, 20)]
    assert all(p["net"] in INPUT_ONLY_OK_ON_USB for p in on_usb)


def test_touch_pin_is_touch_capable():
    touch = [p for p in PINS if p["net"] == "TOUCH"]
    assert touch and all(1 <= p["gpio"] <= 14 for p in touch)


def test_gpio20_does_not_read_pump_gate():
    """GPIO20 复位时带 USB 上拉；接到泵栅极节点会让泵开机自己转，所以栅极只能由 GPIO19 读。"""
    by_gpio = {p["gpio"]: p["net"] for p in PINS}
    assert by_gpio.get(19) == "WATER_HIGH" and by_gpio.get(20) == "PUMP_DIR"


def test_expander_only_inputs_and_no_duplicates():
    """PCF8574 上电所有 IO 为高，只能接输入；它上面的信号不能和原生引脚重复。"""
    exp = SYSTEM["expander_pins"]
    outputs = {"EN", "PWM", "BUZZER", "VIBRATE", "PUMP", "BL"}
    assert not [e for e in exp if any(k in e["net"] for k in outputs)]
    native = {p["net"] for p in PINS}
    assert not ({e["net"] for e in exp} & native)
    assert len({e["port"] for e in exp}) == len(exp) <= 8


def test_onboard_led_pin_left_free():
    """开发板 v1.1 板载 RGB 灯在 GPIO38：只能给它当状态灯，不接外部信号。"""
    assert [p["net"] for p in PINS if p["gpio"] == 38] in ([], ["STATUS_LED"])


def test_power_budget_adds_up():
    b = SYSTEM["power_budget_w"]
    loads = {k: v for k, v in b.items() if isinstance(v, (int, float)) and k not in ("worst_case_total", "realistic_peak")}
    assert sum(loads.values()) == b["worst_case_total"]
    assert b["realistic_peak"] <= 85            # 固件限功率 85W，电源 96W
