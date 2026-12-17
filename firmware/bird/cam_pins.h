// 小鸟板（微雪 ESP32-S3-CAM-OVxxxx，SKU 33699）的引脚。
// 出处：https://docs.waveshare.com/ESP32-S3-CAM-OVxxxx 引脚表（2026-12-17 读）。
// 注意：
//   - 摄像头的 PWDN、功放 NS4150B 的使能，不是直接接 GPIO，而是接在板上的 CH32V003 扩展芯片上（EXIO3、EXIO4）。
//     怎么和它说话（I²C 地址、命令）待查：看微雪例程 03_audio_out_no_tf 里的 IO_EXTENSION_Output()。
//   - 摄像头的 SCCB（7、8）和音频芯片的 I²C 是同一对线。
//   - 麦克风接在 ES7210（录音 ADC），喇叭接在 ES8311（放音）。不是同一颗芯片。
//   - XCLK 频率文档没写（待查：读 examples/Arduino-v3.2.0/examples/02_CameraWebServer）。

#pragma once

namespace campin {
constexpr int PWDN = -1;    // 在扩展芯片 EXIO3 上，待查
constexpr int RESET = -1;   // 文档没写
constexpr int XCLK = 38;
constexpr int SIOD = 8, SIOC = 7;
constexpr int D0 = 45, D1 = 47, D2 = 48, D3 = 46, D4 = 42, D5 = 40, D6 = 39, D7 = 21;   // 文档写 D0–D7
constexpr int VSYNC = 17, HREF = 18, PCLK = 41;
}

namespace audiopin {
constexpr int I2C_SDA = 8, I2C_SCL = 7;          // 和摄像头 SCCB 共用
constexpr int MCLK = 10, SCLK = 11, LRCK = 12;
constexpr int DOUT = 13;   // ESP32 → ES8311（放音）
constexpr int DIN = 14;    // ES7210 → ESP32（录音）
}
