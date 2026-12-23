# 控制板接线表

> 由 `python hardware/circuit/netlist.py` 从 `hardware/circuit/system.yaml` 和 `control_board.yaml` 生成，不要手改。
> 装配第 21 步（接线）照这张表做：每个插座 1 脚在丝印方块焊盘那一侧。

| 位号 | 插座 | 接什么 | 1 脚 | 2 脚 | 3 脚 | 4 脚 | 5 脚 |
|---|---|---|---|---|---|---|---|
| J1 | KF301-5.0-2P | 12V 电源输入（保险丝在板外电源线上） | 12V | GND |  |  |  |
| J2 | XH-2A | 摄像头 微雪 ESP32-S3-CAM-OV5640 5V 供电（Type-C 公头 2 芯电源线） | 5V | GND |  |  |  |
| J3 | XH-4A | 屏幕 A：GND、VCC、SCL(SCK)、SDA(MOSI)——和屏幕排针 1–4 脚同序（2026-12-12 人定） | GND | 3V3 | DISP_SCK | DISP_MOSI |  |
| J4 | XH-4A | 屏幕 B：RST（上电 RC 复位）、DC、CS、BL——和屏幕排针 5–8 脚同序（2026-12-12 人定） | DISP_RST | DISP_DC | DISP_CS | DISP_BL |  |
| J7 | XH-4A | 箱内温湿度 AHT20/30（I2C0，地址 0x38）：VIN、GND、SCL、SDA，和模块排针同序（2026-12-12 人定） | 3V3 | GND | I2C0_SCL | I2C0_SDA |  |
| J8 | XH-4A | 箱外温湿度 AHT20/30（I2C1，地址 0x38）：VIN、GND、SCL、SDA，和模块排针同序（2026-12-12 人定） | 3V3 | GND | I2C1_SCL | I2C1_SDA |  |
| J9 | XH-4A | TVOC SGP41（I2C1）：VIN、GND、SCL、SDA，和模块排针同序（2026-12-12 人定） | 3V3 | GND | I2C1_SCL | I2C1_SDA |  |
| J10 | XH-4A | CO₂ MH-Z19C：1 Vin(5V)、2 GND、3 传感器 RX（←GPIO17）、4 传感器 TX（→GPIO18）——和模块 VIN、GND、RX、TX 同序（2026-12-12 人定） | 5V | GND | CO2_RX | CO2_TX |  |
| J11 | XH-3A | 水温 DS18B20：1 红 3V3、2 黑 地、3 黄 数据 | 3V3 | GND | WATER_TEMP |  |  |
| J12 | XH-2A | 低水位浮球（常开款：闭合 = 有水，断开 = 缺水或断线） | WATER_LOW | GND |  |  |  |
| J13 | XH-3A | 漏水检测比较器小板（在巴士里）：1 VCC（读数时才通电）、2 GND、3 DO；小板另一头 2 根线去箱底探头板 | LEAK_VCC | GND | LEAK |  |  |
| J14 | XH-2A | 触摸电极（只用 1 脚，单根线，尽量短） | TOUCH | 不接 |  |  |  |
| J15 | XH-4A | 按键：1 翻页、2 静音、3 按住说话、4 地（按下接地） | BTN_PAGE | BTN_MUTE | BTN_TALK | GND |  |
| J16 | KF301-5.0-2P | LED 灯板 | 12V | LED_LS |  |  |  |
| J17 | XH-4A | 循环风扇 4 线 PWM 利民 TL-B4010W（1 地、2 12V、3 转速 Sense、4 调速 Control） | GND | 12V | FANC_TACH_F | FANC_PWM |  |
| J18 | XH-4A | 排气风扇 4 线 PWM 利民 TL-B4010W（1 地、2 12V、3 转速 Sense、4 调速 Control） | GND | 12V | FANE_TACH_F | FANE_PWM |  |
| J19 | KF301-5.0-2P | 气泵 | 12V | AIR_LS |  |  |  |
| J20 | XH-2A | 振动马达（5V） | 5V | VIB_LS |  |  |  |
| J21 | XH-2A | 有源蜂鸣器 5V（1 正、2 负） | 5V | BUZ_LS |  |  |  |
| J22 | XH-4A | 泵控制线束：1 去方向开关第 3 组、2 回驱动输入（浮球后）、3 方向开关第 4 组、4 地 | PUMP_EN_R | PUMP_G | PUMP_DIR | GND |  |
| J23 | KF301-5.0-2P | 蠕动泵电源：去方向开关第 1、2 组（换向）再到泵 | 12V | PUMP_LS |  |  |  |
| J24 | KF301-5.0-2P | 暖风 PTC（1 正 12V、2 负 低边） | 12V | PTC_LS |  |  |  |
| J25 | KF301-5.0-2P | 加热垫（板外串 KSD301 温控开关和温度保险丝）（1 正 12V、2 负 低边） | 12V | HEAT_LS |  |  |  |

## 开发板引脚（两条 1×22 排母）

| 开发板引脚号 | 引脚名 | 排母 | 网络 |
|---|---|---|---|
| 1 | 3V3 | J5.1 | 3V3 |
| 2 | 3V3 | J5.2 | 3V3 |
| 3 | RST | J5.3 | 不接 |
| 4 | GPIO4 | J5.4 | TOUCH |
| 5 | GPIO5 | J5.5 | LED_PWM |
| 6 | GPIO6 | J5.6 | HEATER_EN |
| 7 | GPIO7 | J5.7 | FAN_CIRC |
| 8 | GPIO15 | J5.8 | FAN_EXH |
| 9 | GPIO16 | J5.9 | AIR_PUMP |
| 10 | GPIO17 | J5.10 | CO2_RX |
| 11 | GPIO18 | J5.11 | CO2_TX |
| 12 | GPIO8 | J5.12 | I2C0_SDA |
| 13 | GPIO3 | J5.13 | 不接 |
| 14 | GPIO46 | J5.14 | 不接 |
| 15 | GPIO9 | J5.15 | I2C0_SCL |
| 16 | GPIO10 | J5.16 | I2C1_SDA |
| 17 | GPIO11 | J5.17 | I2C1_SCL |
| 18 | GPIO12 | J5.18 | VIBRATE |
| 19 | GPIO13 | J5.19 | BUZZER |
| 20 | GPIO14 | J5.20 | DISP_BL |
| 21 | 5V | J5.21 | 5V |
| 22 | G | J5.22 | GND |
| 23 | G | J6.22 | GND |
| 24 | G | J6.21 | GND |
| 25 | GPIO19 | J6.20 | WATER_HIGH |
| 26 | GPIO20 | J6.19 | PUMP_DIR |
| 27 | GPIO21 | J6.18 | WATER_TEMP |
| 28 | GPIO47 | J6.17 | DISP_DC |
| 29 | GPIO48 | J6.16 | LEAK_PWR_N |
| 30 | GPIO45 | J6.15 | 不接 |
| 31 | GPIO0 | J6.14 | 不接 |
| 32 | GPIO35 | J6.13 | 不接 |
| 33 | GPIO36 | J6.12 | 不接 |
| 34 | GPIO37 | J6.11 | 不接 |
| 35 | GPIO38 | J6.10 | 不接 |
| 36 | GPIO39 | J6.9 | FAN_CIRC_TACH |
| 37 | GPIO40 | J6.8 | DISP_SCK |
| 38 | GPIO41 | J6.7 | DISP_MOSI |
| 39 | GPIO42 | J6.6 | DISP_CS |
| 40 | GPIO2 | J6.5 | PUMP_EN |
| 41 | GPIO1 | J6.4 | PTC_EN |
| 42 | RX | J6.3 | 不接 |
| 43 | TX | J6.2 | 不接 |
| 44 | G | J6.1 | GND |
