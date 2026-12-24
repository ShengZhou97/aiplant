// 小鸟板上的 IO 扩展芯片（CH32V003，I²C 0x24）：管摄像头 PWDN、功放开关等。
// 用法照微雪例程 io_extension.cpp：写 {0x02, 0xFF} = 8 个脚都当输出；写 {0x03, 8 个脚的高低} = 设输出。
// 芯片不能读回输出状态，所以我们自己记着 8 个脚现在是什么（out_）。
#pragma once
#include <stdint.h>

namespace expander {
bool begin();                      // 要先 Wire.begin()
bool set(uint8_t pin, bool high);
bool ok();
}
