# 控制板接线表

> 由 `python hardware/circuit/netlist.py` 从 `hardware/circuit/system.yaml` 和 `control_board.yaml` 生成，不要手改。
> 装配第 21 步（接线）照这张表做：每个插座 1 脚在丝印方块焊盘那一侧。

| 位号 | 插座 | 接什么 | 1 脚 | 2 脚 | 3 脚 | 4 脚 |
|---|---|---|---|---|---|---|
| J1 | KF301-5.0-2P | 12V 电源输入（保险丝在板外电源线上） | 12V | GND |  |  |
| J2 | XH-4A | 5V 降压模块（1 输入 12V、2 地、3 输出 5V、4 地） | 12V | GND | 5V | GND |
| J3 | XH-2A | 摄像头 XIAO ESP32S3 Sense 供电 | 5V | GND |  |  |
| J4 | XH-4A | 屏幕 A：VCC、GND、SCK(CLK)、MOSI(DIN) | 3V3 | GND | DISP_SCK | DISP_MOSI |
| J5 | XH-4A | 屏幕 B：CS、DC、RST、BL | DISP_CS | DISP_DC | DISP_RST | DISP_BL |
| J6 | XH-4A | 箱内温湿度 AHT20（I2C0） | 3V3 | GND | I2C0_SDA | I2C0_SCL |
| J7 | XH-4A | 箱外温湿度 AHT20（I2C1） | 3V3 | GND | I2C1_SDA | I2C1_SCL |
| J8 | XH-4A | TVOC SGP40（I2C1） | 3V3 | GND | I2C1_SDA | I2C1_SCL |
| J9 | XH-4A | CO₂ MH-Z19C：1 Vin(5V)、2 GND、3 传感器 TX（→GPIO18）、4 传感器 RX（←GPIO17） | 5V | GND | CO2_TX | CO2_RX |
| J10 | XH-3A | 水温 DS18B20：1 红 3V3、2 黑 地、3 黄 数据 | 3V3 | GND | WATER_TEMP |  |
| J11 | XH-2A | 低水位浮球（闭合 = 低水位） | WATER_LOW | GND |  |  |
| J12 | XH-3A | 漏水检测模块：1 VCC、2 GND、3 DO | 3V3 | GND | LEAK |  |
| J13 | XH-2A | 触摸电极（只用 1 脚，单根线，尽量短） | TOUCH | 不接 |  |  |
| J14 | KF301-5.0-2P | LED 灯板 | 12V | LED_LS |  |  |
| J15 | XH-3A | 循环风扇（1 红 12V、2 黑 低边、3 黄 转速） | 12V | FANC_LS | FAN_CIRC_TACH |  |
| J16 | XH-3A | 排气风扇（1 红 12V、2 黑 低边、3 黄 转速） | 12V | FANE_LS | FAN_EXH_TACH |  |
| J17 | KF301-5.0-2P | 气泵 | 12V | AIR_LS |  |  |
| J18 | XH-2A | 振动马达（5V） | 5V | VIB_LS |  |  |
| J19 | XH-2A | 有源蜂鸣器 5V（1 正、2 负） | 5V | BUZ_LS |  |  |
| J20 | XH-4A | 泵控制线束：1 去方向开关第 3 组、2 回栅极（浮球后）、3 方向开关第 4 组、4 地 | PUMP_EN_R | PUMP_G | PUMP_DIR | GND |
| J21 | KF301-5.0-2P | 蠕动泵电源：去方向开关第 1、2 组（换向）再到泵 | 12V | PUMP_LS |  |  |
| J22 | KF301-5.0-2P | 暖风 PTC（1 正 12V、2 负 低边） | 12V | PTC_LS |  |  |
| J23 | KF301-5.0-2P | 加热垫（经硬件温控器）（1 正 12V、2 负 低边） | 12V | HEAT_LS |  |  |
| J24 | KF301-5.0-2P | 硬件温控器供电 | 12V | GND |  |  |

## 开发板引脚

| 引脚号 | 引脚名 | 网络 |
|---|---|---|
| 1 | 3V3 | 3V3 |
| 2 | 3V3 | 3V3 |
| 3 | RST | 不接 |
| 4 | GPIO4 | TOUCH |
| 5 | GPIO5 | LED_PWM |
| 6 | GPIO6 | HEATER_EN |
| 7 | GPIO7 | FAN_CIRC |
| 8 | GPIO15 | FAN_EXH |
| 9 | GPIO16 | AIR_PUMP |
| 10 | GPIO17 | CO2_RX |
| 11 | GPIO18 | CO2_TX |
| 12 | GPIO8 | I2C0_SDA |
| 13 | GPIO3 | 不接 |
| 14 | GPIO46 | 不接 |
| 15 | GPIO9 | I2C0_SCL |
| 16 | GPIO10 | I2C1_SDA |
| 17 | GPIO11 | I2C1_SCL |
| 18 | GPIO12 | VIBRATE |
| 19 | GPIO13 | BUZZER |
| 20 | GPIO14 | DISP_BL |
| 21 | 5V | 5V |
| 22 | G | GND |
| 23 | G | GND |
| 24 | G | GND |
| 25 | GPIO19 | WATER_HIGH |
| 26 | GPIO20 | PUMP_DIR |
| 27 | GPIO21 | WATER_TEMP |
| 28 | GPIO47 | DISP_DC |
| 29 | GPIO48 | DISP_RST |
| 30 | GPIO45 | 不接 |
| 31 | GPIO0 | 不接 |
| 32 | GPIO35 | 不接 |
| 33 | GPIO36 | 不接 |
| 34 | GPIO37 | 不接 |
| 35 | GPIO38 | 不接 |
| 36 | GPIO39 | FAN_CIRC_TACH |
| 37 | GPIO40 | DISP_SCK |
| 38 | GPIO41 | DISP_MOSI |
| 39 | GPIO42 | DISP_CS |
| 40 | GPIO2 | PUMP_EN |
| 41 | GPIO1 | PTC_EN |
| 42 | RX | 不接 |
| 43 | TX | 不接 |
| 44 | G | GND |
