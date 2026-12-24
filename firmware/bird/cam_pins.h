// 小鸟板（微雪 ESP32-S3-CAM-OVxxxx，SKU 33699）的引脚。
// 出处：https://docs.waveshare.com/ESP32-S3-CAM-OVxxxx 引脚表（2026-12-17 读）。
// 注意：
//   - 摄像头的 PWDN、功放 NS4150B 的使能，不是直接接 GPIO，而是接在板上的 CH32V003 扩展芯片上（见下面 exio）。
//     怎么和它说话：照微雪例程 io_extension.cpp（写 {0x02,模式}、{0x03,输出}），见 bird/expander.cpp。
//   - 摄像头的 SCCB（7、8）和音频芯片的 I²C 是同一对线。
//   - 麦克风接在 ES7210（录音 ADC），喇叭接在 ES8311（放音）。不是同一颗芯片。
//   - XCLK 20MHz：微雪例程 02_CameraWebServer 的 config.xclk_freq_hz = 20000000。

#pragma once
#include <stdint.h>

namespace campin {
constexpr int PWDN = -1;    // 不是 GPIO：在扩展芯片 EXIO3 上，见下面 exio
constexpr int RESET = -1;   // 文档没写
constexpr int XCLK = 38;
constexpr int SIOD = 8, SIOC = 7;
constexpr int D0 = 45, D1 = 47, D2 = 48, D3 = 46, D4 = 42, D5 = 40, D6 = 39, D7 = 21;   // 文档写 D0–D7
constexpr int VSYNC = 17, HREF = 18, PCLK = 41;
}

// 音频引脚。出处：微雪例程 examples/Arduino-v3.2.0/examples/03_audio_out_no_tf 和 06_esp_sr（2026-12-17 读）：
//   I2S_DOUT_PIN GPIO_NUM_14、I2S_DIN_PIN GPIO_NUM_13（站在 ESP32 这边说“出”和“进”）。
//   注意：之前照文档写的是 DOUT 13、DIN 14，和例程代码正好反了。以能跑的例程代码为准（课程第 38 课）。
namespace audiopin {
constexpr int I2C_SDA = 8, I2C_SCL = 7;          // 和摄像头 SCCB、扩展芯片共用一条 I²C
constexpr int MCLK = 10, SCLK = 11, LRCK = 12;
constexpr int DOUT = 14;   // ESP32 → ES8311 的 DSDIN（放音）
constexpr int DIN = 13;    // ES7210 的 SDOUT → ESP32（录音）
}

// I²C 地址。出处：微雪例程 + 原理图（ES7210 旁标 0x40；ES8311 的 CE 脚接下拉电阻）
namespace i2caddr {
constexpr uint8_t EXPANDER = 0x24;   // CH32V003 扩展芯片（io_extension.h：IO_EXTENSION_ADDR 0x24）
constexpr uint8_t ES8311 = 0x18;     // 放音（es8311.h：ES8311_ADDRRES_0 0x18u，CE 接低）
constexpr uint8_t ES7210 = 0x40;     // 录音（06_esp_sr.ino：ES7210_I2C_ADDR 0x40）
}

// 扩展芯片的脚。出处：微雪例程的用法（不是例程注释——它的注释是从别的板子抄来的，对不上）：
//   02/03/05/06 开机都先 IO_EXTENSION_Output(IO_6, 1)；03 放音前 IO_EXTENSION_Output(IO_4, 1)。
//   微雪文档：功放使能 PA_CTRL 在 EXIO4，摄像头 PWDN 在 EXIO3（PWDN 高 = 摄像头断电，所以保持低）。
//   EXIO6 的作用待查（原理图太小看不清）——照例程拉高。
namespace exio {
constexpr uint8_t CAM_PWDN = 3, PA_EN = 4, EXIO6 = 6;   // EXIO6：例程开机就拉高，作用待查
}
