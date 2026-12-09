# BOM（物料清单）

> 由 `tools/bom_report.py` 从 `hardware/bom.yaml` 和模块库自动生成，**不要手改**。
> 价格以模块库为准（标价 / 实付）。“需要人提供商品页”的行：请按“要求”一栏搜索，把 2–3 个候选页面发给 AI。

进度：🟡 有候选待人选 15，✅ 已选定 7，⬜ 未开始 22，🔎 AI 查资料 3，👤 需要人提供商品页 2

## 电子模块

| 项目 | 数量 | 要求 | 模块库 | 价格 | 状态 |
|---|---|---|---|---|---|
| ESP32-S3 开发板（`mcu`） | 1 | 乐鑫官方 ESP32-S3-DevKitC-1，**v1.1 版、N16R8**（v1.1 板载灯在 GPIO38；v1.0 在 GPIO48，会和屏幕 RST 冲突）；引脚完全兼容的仿制板也可以，但要看清版本 | [esp32-s3-devkitc-1](../library/modules/mcu/esp32-s3-devkitc-1.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| 2.4 寸屏（`display`） | 1 | 2.4 寸 240×320 SPI 屏（ILI9341），3.3V 能用；竖装时宽度 ≤ 约 60mm（控制盒正面约 70mm）；背光脚（BL / LED）单独引出；带不带触摸、SD 卡都可以；对比：[display.md](../library/modules/compare/display.md) | [waveshare-2in4-lcd](../library/modules/display/waveshare-2in4-lcd.yaml)（L1） | 待核实 | ✅ 已选定 |
| 摄像头（`camera`） | 1 | XIAO ESP32S3 **Sense** 版（带摄像头扩展板）；看清是 OV5640 还是 OV3660；最好能配广角镜头（拍摄距离只有约 40cm）；对比：[camera.md](../library/modules/compare/camera.md) | [xiao-esp32s3-sense](../library/modules/camera/xiao-esp32s3-sense.yaml)（L1） | 待核实 | ✅ 已选定 |
| CO₂ 传感器（`co2`） | 1 | MH-Z19C（不是 B）；固件里会关掉自动校准；对比：[co2-sensor.md](../library/modules/compare/co2-sensor.md) | [mh-z19c](../library/modules/sensor/mh-z19c.yaml)（L1） | ¥150（标价） | ✅ 已选定 |
| 箱内温湿度传感器（`th-inside`） | 1 | 温湿度，I²C（地址 0x38，放在箱内总线）；耐长期高湿；带遮光罩 | [aht20](../library/modules/sensor/aht20.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| 箱外温湿度传感器（`th-outside`） | 1 | 同上，放在箱外总线（和箱内的地址相同，所以分两条总线） | [aht20](../library/modules/sensor/aht20.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| TVOC 传感器（`tvoc`） | 1 | TVOC 趋势，I²C 地址不能是 0x38；显示时标“仅供参考” | [sgp40](../library/modules/sensor/sgp40.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| 水温探头（`water-temp`） | 1 | 不锈钢外壳防水探头，单总线，配 4.7kΩ 上拉；线长 ≥ 1m（要绕到顶板穿线孔再到控制盒） | [ds18b20-waterproof](../library/modules/sensor/ds18b20-waterproof.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| 低水位浮球（`float-low`） | 1 | PP 浮球开关（不要黄铜），低水位报警 | [rs-pp-reed-float-switch](../library/modules/sensor/rs-pp-reed-float-switch.yaml)（L0） | 待核实 | 🟡 有候选待人选 |
| 高水位浮球（`float-high`） | 1 | PP 浮球开关，高水位，一个常开 / 常闭触点即可（第 5 步：串在泵 MOSFET 栅极信号里，电流几乎为零；ESP32 读栅极节点就知道水满）。液面到了要“断开” | [rs-pp-reed-float-switch](../library/modules/sensor/rs-pp-reed-float-switch.yaml)（L0） | 待核实 | 🟡 有候选待人选 |
| 漏水检测模块（`leak`） | 1 | 漏水检测模块，数字输出（3.3V）；放在底板上 | — | — | ⬜ 未开始 |
| LED 植物灯板（`grow-light`） | 1 | 植物灯板约 200×200mm、约 20W，散热片能从顶板开孔伸出；必须能 PWM 调光（恒流驱动带 PWM/DIM 输入，或 12V 灯板 + MOS） | — | — | 🔎 AI 查资料 |
| 加热垫（`heat-pad`） | 1 | 12V 硅胶加热垫约 30W、约 150×150mm；配硬件温控器（35°C 断电）和温度保险丝 | [rs-731-366-heat-pad](../library/modules/actuator/rs-731-366-heat-pad.yaml)（L0） | 待核实 | 🟡 有候选待人选 |
| PTC 发热片（`ptc-heater`） | 1 | 12V PTC 恒温发热片约 40W（表面温度选低一档），或现成 12V PTC 暖风模块（风扇 + 发热片一体）；尺寸能装在 40mm 风扇前；看清启动电流（按约 8A 设计） | [tru-2887003-ptc-heater](../library/modules/actuator/tru-2887003-ptc-heater.yaml)（L0） | 待核实 | 🟡 有候选待人选 |
| 循环风扇（`fan-circ`） | 1 | 40mm 12V 风扇，常开低速，安静；低边 PWM 调速；必须 3 线带转速信号（PTC 联锁用） | [noctua-nf-a4x10-flx](../library/modules/actuator/noctua-nf-a4x10-flx.yaml)（L0） | 待核实 | 🟡 有候选待人选 |
| 排气风扇（`fan-exh`） | 1 | 40mm 12V 风扇，装在顶板后右，间歇排气 | [noctua-nf-a4x10-flx](../library/modules/actuator/noctua-nf-a4x10-flx.yaml)（L0） | 待核实 | 🟡 有候选待人选 |
| 气泵（含气石、止回阀）（`air-pump`） | 1 | 小型鱼缸气泵 5V 或 12V，适合 4–5L 水箱；安静；配气石、止回阀、食品级硅胶气管 | — | — | 🔎 AI 查资料 |
| 蠕动泵（`peristaltic-pump`） | 1 | 12V 蠕动泵，可正反转；能把液体抬过约 65cm（桌面水瓶 → 顶板 → 水箱）；流量最好 ≥ 50mL/min。第 5 步：自带管子如果不是食品级，换食品级硅胶管或 PharMed 管；排水前先正转把管子灌满（自吸只有约 0.5m） | [adafruit-1150-peristaltic-pump](../library/modules/actuator/adafruit-1150-peristaltic-pump.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| 振动马达（`vibrator`） | 1 | 小振动马达 3–5V（授粉），挂在吊绳挂钩处 | — | — | ⬜ 未开始 |
| 蜂鸣器（`buzzer`） | 1 | 有源蜂鸣器 3.3–5V（报警） | — | — | ⬜ 未开始 |
| 5V 降压模块（`buck-5v`） | 1 | 12V → 5V 降压，≥ 2A（ESP32、CO₂ 传感器、振动马达、摄像头峰值约 0.35A、可能的 5V 气泵） | [pololu-d24v22f5](../library/modules/power/pololu-d24v22f5.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| 12V 8A 电源适配器（`psu-12v`） | 1 | 12V 8A（96W）桌面电源适配器，有 3C 认证。第 5 步：不用圆口插头，输出线直接接控制板螺丝端子（剪掉插头，或买裸线 / 端子输出的） | — | — | 🔎 AI 查资料 |
| 硬件温控器（`thermostat-hw`） | 1 | 独立硬件温控器（加热垫超过 35°C 断电），12V 供电，探头贴加热垫 | — | — | ⬜ 未开始 |

## 零件 / 材料

| 项目 | 数量 | 要求 | 模块库 | 价格 | 状态 |
|---|---|---|---|---|---|
| 触摸电极（不锈钢丝）（`touch-electrode`） | 1 | 316（或 304）不锈钢丝，约 Ø1mm × 200mm；接 ESP32 触摸引脚 GPIO4 | — | — | ⬜ 未开始 |
| 小电流 MOSFET（`mos-driver`） | 6 | 低边 N-MOS，3.3V 栅极能完全导通（看 Vgs=2.5V 的导通电阻），2A 以下的小负载：灯、循环风扇、排气风扇、气泵、蠕动泵、振动马达 | [ao3400a](../library/modules/power/ao3400a.yaml)（L0） | 待核实 | 🟡 有候选待人选 |
| 大电流 MOSFET（`mos-power`） | 2 | 大电流通道：PTC（约 4A，启动约 8A）和加热垫（约 2.5A）。人自己用电烙铁焊，所以用 TO-252 的 AOD4184A + 12V 栅极驱动（AONR34332C 是 DFN，要热风枪） | [aod4184a](../library/modules/power/aod4184a.yaml)（L1） | 待核实 | ✅ 已选定 |
| 栅极驱动芯片（`gate-driver`） | 2 | 把 3.3V 信号变成 12V 栅极驱动，推 AOD4184A；输入阈值 ≤ 2.4V；SOT-23-5 能手焊 | [ucc27517a](../library/modules/power/ucc27517a.yaml)（L1） | 待核实 | ✅ 已选定 |
| 控制板（`control-pcb`） | 1 | 控制板（嘉立创打样）：插 ESP32 开发板、PCF8574、MOSFET、螺丝端子 KF301（C474881）、传感器插座 XH（C2904944）、防浪涌 SMBJ15A（C357961）、续流二极管 1N5819W（C2905650）、电阻电容。第 6 步出原理图和板子 | — | — | ⬜ 未开始 |
| IO 扩展芯片（`io-expander`） | 1 | ESP32 引脚已用完：扩展风扇转速检测（PTC 联锁要用）、按键等输入。上电 IO 全为高，只做输入，不控制负载 | [pcf8574](../library/modules/io/pcf8574.yaml)（L1） | 待核实 | 🟡 有候选待人选 |
| 保险丝 + 保险丝座（`fuse`） | 1 | 8A 保险丝 + 保险丝座，串在 12V 总输入 | — | — | ⬜ 未开始 |
| 温度保险丝（`thermal-fuse`） | 2 | 温度保险丝，加热垫和 PTC 各一个；动作温度第 5 步按真实部件定 | — | — | ⬜ 未开始 |
| 四刀双掷方向开关（`dir-switch`） | 1 | 第 5 步改为四刀双掷（4PDT）拨动开关：两组给泵换向，一组让高水位浮球只在补水档起作用，一组给 ESP32 读档位（GPIO20）；触点电流 ≥ 0.5A | — | — | ⬜ 未开始 |
| 有机玻璃展示盒（`display-box`） | 1 | 有机玻璃展示盒，内径 25×25×60cm，透明板 2.5mm，上下密度板 12mm，前开门（人已选定，价格待人填） | — | — | ✅ 已选定 |
| 控制盒（ABS）（`control-box`） | 1 | 现成 ABS 盒，约 70×200×170mm（宽 70–90 都可以）；正面能开屏幕窗口 | — | — | 👤 需要人提供商品页 |
| 水箱（带盖）（`reservoir`） | 1 | 食品级 PP（底标 5）或 HDPE（底标 2）收纳盒，深色或黑色不透光，带盖；外形约 200×200×150mm，宽和深都不超过 225mm；底要平 | — | — | 👤 需要人提供商品页 |
| 定植杯 + 海绵（`net-cup`） | 1 | 2 寸（约 Ø52mm）PP 定植杯 + 水培海绵 / 岩棉块 | — | — | ⬜ 未开始 |
| 硅胶条（`silicone-strip`） | 1 | 硅胶条：水箱限位、风扇支架固定 | — | — | ⬜ 未开始 |
| 食品级硅胶管 + 快插接头（`tubing`） | 1 | 食品级硅胶管：气管、吹气管、补水 / 排水管（内径按泵和气泵接口），约 5m；快插接头若干；蠕动泵管按泵的规格（食品级） | — | — | ⬜ 未开始 |
| 吹气口套件（`breath-kit`） | 1 | 吹气口：吹嘴、单向阀、小冷凝瓶、过滤棉 | — | — | ⬜ 未开始 |
| 支架（3D 打印）（`brackets`） | 1 | 风扇 + PTC 支架、摄像头支架、箱内传感器遮光罩（3D 打印或现成件，第 5 步出图） | — | — | ⬜ 未开始 |
| 穿线孔硅胶塞（`grommet`） | 1 | 顶板穿线孔硅胶塞 / 过线护套 | — | — | ⬜ 未开始 |
| 黑膜、网格纸、吊绳挂钩（`misc-decor`） | 1 | 前门下部黑膜、后板 1cm 网格纸、吊绳和挂钩 | — | — | ⬜ 未开始 |
| 桌边水瓶（`bottle`） | 1 | 约 5L 食品级深色带盖水瓶（桌边补水 / 接旧液） | — | — | ⬜ 未开始 |

## 耗材

| 项目 | 数量 | 要求 | 模块库 | 价格 | 状态 |
|---|---|---|---|---|---|
| 防水漆（`mdf-sealer`） | 1 | 防水漆（刷密度板底板内侧和顶板孔壁） | — | — | ⬜ 未开始 |
| 鱼缸硅胶（`aquarium-silicone`） | 1 | 鱼缸专用硅胶（不含防霉剂） | — | — | ⬜ 未开始 |
| Micro-Tom 种子（`seeds`） | 1 | Micro-Tom 种子（已购买 10 粒） | — | — | ✅ 已选定 |
| 营养液（`nutrient`） | 1 | 果菜类水培专用营养液（A/B 液或一体） | — | — | ⬜ 未开始 |
| pH 调节液（`ph-adjust`） | 1 | 水培专用 pH 上升液、pH 下降液 | — | — | ⬜ 未开始 |

## 工具

| 项目 | 数量 | 要求 | 模块库 | 价格 | 状态 |
|---|---|---|---|---|---|
| TDS 笔 + pH 笔（`tds-ph-pen`） | 1 | TDS 笔 + pH 笔（读到 0.1）+ 校准粉；可买套装 | — | — | ⬜ 未开始 |
