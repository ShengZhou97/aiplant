"""把自测程序和它用到的共用代码拼成一个文件，方便贴进 Wokwi 网页模拟器。

为什么要这个脚本：Wokwi 新建项目只有一个 sketch.ino。手工拼容易拼错、跟源文件对不上；
用脚本拼，跑的一定是源文件本身（课程第 23 课：三层测试）。

用法（在 firmware 文件夹里）：
    .venv\\Scripts\\python tools\\wokwi_bundle.py 输出文件.ino

做的事：按顺序把文件接起来，去掉 #include "..."（已经拼进来了）和 #pragma once，
再去掉整行注释，让文件小一点（源文件里的注释不受影响）。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "lib/aiplant_core/src/aiplant_config.h",
    "lib/aiplant_core/src/safety.h",
    "lib/aiplant_core/src/safety.cpp",
    "lib/aiplant_core/src/plant_clock.h",
    "lib/aiplant_core/src/plant_clock.cpp",
    "lib/aiplant_core/src/talk_gate.h",
    "tests/safety_selftest/main.cpp",
]


def bundle() -> str:
    parts = ["// 由 tools/wokwi_bundle.py 自动生成，不要手改。源文件见 firmware/lib 和 firmware/tests\n",
             "#include <Arduino.h>\n"]
    for f in FILES:
        text = (ROOT / f).read_text(encoding="utf-8")
        text = re.sub(r'^\s*#include\s+"[^"]+"\s*$', "", text, flags=re.M)
        text = re.sub(r"^\s*#pragma once\s*$", "", text, flags=re.M)
        text = re.sub(r"^\s*//.*$", "", text, flags=re.M)      # 整行注释
        text = re.sub(r"\n\s*\n+", "\n", text)                  # 多余空行
        parts.append(f"// ===== {f} =====\n{text}\n")
    return "".join(parts)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".pio" / "wokwi_selftest.ino"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(bundle(), encoding="utf-8")
    print(f"写好了：{out}（{out.stat().st_size} 字节）")
