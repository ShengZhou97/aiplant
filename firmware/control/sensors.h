// 控制板的传感器驱动（M3）：把各个传感器读进 Readings。
// 全部“不卡住”：发出测量命令后不 delay 等，而是下一轮再回来取结果（课程第 2、31 课）。

#pragma once
#include <stdint.h>
#include "readings.h"

namespace sensors {
void begin();
// 每 100ms 调一次。pump_on = 这一轮泵开着没有（判断“水满”要用）
void poll(uint32_t now_ms, bool pump_on);
const Readings& get();
// 串口调试：打印一行原始读数
void printRaw();
#if defined(AIPLANT_SIM) && AIPLANT_SIM
Readings& simWritable();   // 模拟版：串口命令直接改读数
#endif
}
