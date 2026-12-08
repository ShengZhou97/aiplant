"""案例：ESP32-S3 引脚分配没有冲突，也没有占用启动、串口、PSRAM 引脚。"""
from collections import Counter
from pathlib import Path

import yaml

PINS = yaml.safe_load((Path(__file__).resolve().parent.parent / "hardware/circuit/system.yaml")
                      .read_text(encoding="utf-8"))["pins"]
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
