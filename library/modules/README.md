# 模块总结表

> 由 `tools/check.py` 从 YAML 自动生成，**不要手改**。“待核实”表示数据还没查证。

| 模块 | 做什么 | 关键参数 | 接口 | 嘉立创编号 | 价格 | 验证 | 用于 |
|---|---|---|---|---|---|---|---|
| [Adafruit 1150 12V 蠕动泵](actuator/adafruit-1150-peristaltic-pump.yaml) | 用电机挤压硅胶管来输送液体，反接电源就反向 | 12V，200–300mA，最大约 100mL/min，能自吸约 0.5m 水柱 | 直流电机 | 未查 | 待核实 | L1 | aiplant |
| [Noctua NF-A4x10 FLX 40mm 12V 风扇](actuator/noctua-nf-a4x10-flx.yaml) | 小风扇：箱内循环或排气 | 40×40×10mm，12V 0.05A，8.2m³/h，17.9dB(A)，3 线带转速信号（资料摘要，待通读） | 直流风扇、转速信号 | 未查 | 待核实 | L0 | aiplant |
| [Noctua NF-A4x10 PWM 40mm 12V 4 线风扇](actuator/noctua-nf-a4x10-pwm.yaml) | 小风扇：箱内循环（PWM 低速常开）和排气（间歇） | 40×40×10mm，12V，4 线（GND、12V、转速、PWM），0–5000rpm，**0% PWM 时停转**，8.9m³/h，19.6dB(A)，典型 0.03A | 直流风扇、PWM 调速、转速信号 | 未查 | ¥125（标价，2026-12-10） | L1 | aiplant |
| [RS PRO 731-366 12V 30W 硅胶加热垫 150×200mm](actuator/rs-731-366-heat-pad.yaml) | 贴在水箱下面加热营养液（根温） | 12V DC，30W，150×200mm，背胶，厚 1.4mm（资料摘要，待通读） | 电阻负载 | 未查 | 待核实 | L0 | aiplant |
| [TRU Components 2887003 12V 50W PTC 发热元件](actuator/tru-2887003-ptc-heater.yaml) | 恒温 PTC 发热片：风扇吹过变成暖风 | 12V，额定约 4A，启动冲击约 8A，95×31×25mm（资料摘要，待通读） | 电阻负载 | 未查 | 待核实 | L0 | aiplant |
| [安信可 ESP32-CAM（OV2640）](camera/esp32-cam-ai-thinker.yaml) | 备选摄像头：定时拍照，Wi-Fi 上传 | OV2640，27×40.5×4.5mm；PSRAM 资料说法不一（4MB / 8MB）；需要稳定 5V，供电弱会反复重启 | WiFi | C277946 | 待核实 | L0 | aiplant |
| [Seeed XIAO ESP32S3 Sense（带摄像头扩展板）](camera/xiao-esp32s3-sense.yaml) | 定时给整株植物拍照，通过 Wi-Fi 上传 | OV5640（过渡期可能是 OV3660），8MB PSRAM + 8MB Flash，21×17.8×15mm，USB-C 5V，拍照平均约 140mA | WiFi | 未查 | ¥150（标价，2026-12-10） | L1 | aiplant |
| [金逸晨 2.4 寸 TFT SPI 模块 GMT024-8p10p-SPI（ST7789，240×320）](display/gmt024-st7789.yaml) | 控制盒正面的屏幕：时间、表情、温湿度、提醒 | 2.4 寸 240×320，ST7789，SPI，8 针 2.54mm 排针；PCB 外形 42.72×70.30mm，竖装；背光脚单独引出（板上三极管驱动） | SPI | 未查 | ¥12.9（标价，2026-12-10） | L1 | aiplant |
| [微雪 1.54inch LCD Module（ST7789VW，240×240 方屏）](display/waveshare-1in54-lcd.yaml) | 备选屏幕：1:1 方屏 | 1.54 寸 240×240，ST7789VW，SPI，3.3/5V；外形 50×35mm，显示区 27.72mm 见方 | SPI | 未查 | 待核实 | L1 | aiplant |
| [微雪 2.4inch LCD Module（ILI9341，240×320）](display/waveshare-2in4-lcd.yaml) | 控制盒正面的屏幕：时间、表情、温湿度、提醒 | 2.4 寸 240×320，ILI9341，4 线 SPI，3.3/5V 供电；外形 70.5×43.3mm，竖着装放进约 70mm 宽的控制盒正面 | SPI | 未查 | 待核实 | L1 | aiplant |
| [TI PCF8574 I²C 8 位 IO 扩展（芯片或模块）](io/pcf8574.yaml) | 引脚用完后扩展 8 个 IO：风扇转速检测、按键、指示灯等低速信号 | I²C 100kHz，7 位地址 0x20–0x27；上电所有 IO 为高（弱上拉）；每脚最多灌 25mA，拉出只有约 30–310µA | I2C | C2652271 | 待核实 | L1 | aiplant |
| [乐鑫 ESP32-S3-DevKitC-1 开发板（模组 N8R8 或 N16R8）](mcu/esp32-s3-devkitc-1.yaml) | 主控：读传感器、控制执行器、驱动屏幕、Wi-Fi 上传 | 双核 LX7，Wi-Fi 802.11b/g/n + 蓝牙 5 (LE)；IO 3.3V（最高 3.6V）；八线 PSRAM 模组环境温度上限 65°C；触摸只在 GPIO1–14 | I2C、SPI、UART、WiFi、BLE | C20541519 | ¥29.47（标价，2026-12-10） | L1 | aiplant |
| [AO3400A 逻辑电平 N-MOS（SOT-23）](power/ao3400a.yaml) | 3.3V 单片机引脚直接控制 12V 负载的低边开关 | 30V，5.7A，Vgs=2.5V 时导通电阻 <48mΩ，3.3V 栅极可用（资料摘要，待通读） | 开关 | C700953 | 待核实 | L0 | aiplant |
| [AOS AOD4184A N-MOS（TO-252）](power/aod4184a.yaml) | 大电流低边开关（配 12V 栅极驱动芯片）：PTC 暖风、加热垫 | 40V；Vgs=10V 时导通电阻 ≤7mΩ；阈值最高 2.6V，3.3V 不能直接驱动，要配 UCC27517A；TO-252 电烙铁能焊 | 开关 | C99124 | 待核实 | L1 | aiplant |
| [AOS AONR34332C 逻辑电平 N-MOS（DFN 3.3×3.3）](power/aonr34332c.yaml) | 大电流低边开关：3.3V 引脚直接驱动 PTC 暖风（约 4A，启动约 8A）和加热垫（约 2.5A） | 30V；Vgs=2.5V 时导通电阻 ≤2.9mΩ；4A 时损耗约 0.05W；Vgs 最大 ±12V；DFN 封装要回流焊（嘉立创贴片） | 开关 | C3288319 | 待核实 | L1 | aiplant |
| [Pololu D24V22F5 5V 2.5A 降压模块](power/pololu-d24v22f5.yaml) | 把 12V 降成 5V | 输入 5.3–36V，输出 5V ±4%，约 2.5A，效率 85–95% | 电源 | 未查 | 待核实 | L1 | aiplant |
| [TI UCC27517A 低边栅极驱动（SOT-23-5）](power/ucc27517a.yaml) | 把 ESP32 的 3.3V 信号变成 12V 栅极驱动，推动 AOD4184A | 供电 4.5–18V（接 12V）；输入高电平阈值最高 2.4V，3.3V 能直接驱动；峰值 4A 拉 / 灌；SOT-23-5 电烙铁能焊 | 开关 | C2653784 | 待核实 | L1 | aiplant |
| [Aosong AHT20 温湿度传感器（模块）](sensor/aht20.yaml) | 测量温度和相对湿度 | I²C 0x38（不能改），2.2–5.5V，±2%RH、±0.3°C；长期 >80%RH 会漂移 | I2C | C2757850 | 待核实 | L1 | aiplant |
| [DS18B20 不锈钢防水温度探头](sensor/ds18b20-waterproof.yaml) | 测营养液水温（单总线） | 3.0–5.5V，±0.5°C（-10–85°C），4.7kΩ 上拉；市售探头大多是仿制芯片 | 1-Wire | C5451632 | 待核实 | L1 | aiplant |
| [Winsen MH-Z19C 红外 CO₂ 传感器](sensor/mh-z19c.yaml) | 测量空气中的 CO₂ 浓度（NDIR 红外，真测量） | 5V 供电（至少留 150mA），UART 3.3V 电平，400–5000ppm，±(50ppm+5%)，T90<120s | UART、PWM | 库里没有 | ¥150（标价，2026-12-08） | L1 | aiplant |
| [PP 浮球干簧管液位开关（RS PRO 一类）](sensor/rs-pp-reed-float-switch.yaml) | 液位到了就通断：低水位报警、高水位停泵 | PP 外壳，干簧触点 10W DC、最大 0.5A（资料摘要，待通读） | 开关 | 未查 | 待核实 | L0 | aiplant |
| [Sensirion SCD41 光声 CO₂ 传感器](sensor/scd41.yaml) | 测量空气中的 CO₂ 浓度（光声原理，真测量），同时给出温湿度 | I²C 0x62，2.4–5.5V，400–5000ppm ±(40ppm+5%)，10.1×10.1×6.5mm | I2C | C3659362 | 待核实 | L1 | aiplant |
| [Senseair S8 LP（004-0-0053）红外 CO₂ 传感器](sensor/senseair-s8-lp.yaml) | 测量空气中的 CO₂ 浓度（NDIR 红外，真测量） | UART（Modbus），4.5–5.25V，400–2000ppm ±(40ppm+3%)，湿度只到 85% | UART、Modbus、PWM | 未查 | 待核实 | L1 | aiplant |
| [Sensirion SGP40 VOC 传感器（模块）](sensor/sgp40.yaml) | 反映空气中挥发性有机物（TVOC）的变化趋势，只作参考 | I²C 0x59，芯片 1.7–3.6V（模块 3–5V），输出原始值，VOC 指数 0–500 由主机算法计算 | I2C | C2874215 | 待核实 | L1 | aiplant |

## 对比报告

- [摄像头对比：XIAO ESP32S3 Sense 还是 ESP32-CAM](compare/camera.md)
- [CO₂ 传感器对比：MH-Z19C / SCD41 / Senseair S8 LP](compare/co2-sensor.md)
- [屏幕对比：2.4 寸 240×320 还是 1.54 寸方屏](compare/display.md)
