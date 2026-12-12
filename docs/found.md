# 人找到的东西（人填，AI 读）

> bom.md、purchase.md 是脚本从 `hardware/bom.yaml` 生成的，手改会被覆盖。**找到东西就填这张表**，AI 读了以后改 bom.yaml、模块库，再重新生成。
> 每行填一个就行，不用全填。链接贴商品页（立创写 C 编号）；价格写你看到的标价和日期；手册、参数截图放 `library/datasheets/<id>/`。
> 看不懂的要求见 [taobao-search.md](taobao-search.md)。

| id | 东西 | 链接或 C 编号 | 标价（日期） | 备注（规格、型号、想问的） |
|---|---|---|---|---|
| `mcu` | ESP32-S3 开发板 |https://detail.tmall.com/item.htm?adType=ad&from=cart&id=887690740161&mi_id=0000sronpYvnHOUoyOKW9iPHmS_c14UIZ93nJGI0nAhNBQ8&skuId=5749012884645&spm=a1z0d.6639537%2F202410.item.d887690740161.790a7484kROJah&upStreamPrice=2947&xxc=ad_ztc  |  |  |
| `display` | 2.4 寸屏 | 金逸晨2.4TFT ST7789 https://item.taobao.com/item.htm?abbucket=9&id=672909063217&mi_id=00005aybJrlA2ccYJJnmNzVqrgYJMc-GjSOcQGPKlR5hJDA&ns=1&priceTId=2100c8c817968789153194024e0a32&skuId=6080988674053&spm=a21n57.1.hoverItem.1&utparam=%7B%22aplus_abtest%22%3A%2283576d509c39398fcf8e1a6f04f71188%22%7D&xxc=taobaoSearch |  |  |
| `camera` | 摄像头 | 人选定：微雪 ESP32-S3-CAM-OV5640（淘宝 原装进口开发板代理商） | ¥119（2026-12-10） | 8MB PSRAM，OV5640，USB-C；尺寸和供电到货实测；删掉鲸伟速 ¥150 的摄像头模块 |
| `co2` | CO₂ 传感器 |  |  |  |
| `th-inside` | 箱内温湿度传感器 |  |  |  |
| `th-outside` | 箱外温湿度传感器 |  |  |  |
| `tvoc` | TVOC 传感器 |  |  |  |
| `water-temp` | 水温探头 | 华北传感器仪表工厂店 https://item.taobao.com/item.htm?id=20182609144 | ¥16 券后（2026-12-10） | 选“2米 + DS18B20进口”；购物车里 300mm 那个删掉；问客服探头是不是 304 圆底 |
| `float-low` | 低水位浮球 |  |  |  |
| `float-high` | 高水位浮球 |  |  |  |
| `leak` | 漏水检测模块 |  |  |  |
| `touch-electrode` | 触摸电极（不锈钢丝） |  |  |  |
| `grow-light` | LED 植物灯板 | 人找：D18115 圆形恒压灯板 https://item.taobao.com/item.htm?id=958649895816 | ¥18 + 运费 ¥4（2026-12-10） | 选“【12V】直径145MM/24W”+“暖白”；已在购物车。问客服：12V 实际电流、灯珠数和流明 |
| `heat-pad` | 加热垫 | 苏州骏达电热设备 https://item.taobao.com/item.htm?id=660269229813 （定做） | ¥35 客服报价（2026-12-10） | 150×150mm、12V、30W、3M 背胶；客服确认可做。到货量电阻约 4.8Ω |
| `ptc-heater` | PTC 发热片 | AI 候选：PTC之家 DQ-54B2-12V-50W 波纹空气加热器 92×31×25mm https://item.taobao.com/item.htm?id=42596000020 | ¥13.2 券后（2026-12-10） | 购物车里云起电热 25×20 小贴片删掉；问客服：恒温温度、50W 时的风量、启动电流 |
| `fan-circ` | 循环风扇 | 正品 Noctua NF-A4x10 PWM，noctua旗舰店 https://detail.tmall.com/item.htm?id=576157856375 | ¥125 ×2（2026-12-10） | 人定；AI 已加购 2 个（循环 + 排气） |
| `fan-exh` | 排气风扇 | 同上 |  | 和循环风扇一起买了 2 个 |
| `air-pump` | 气泵（含气石、止回阀） | 人加购：海漫 12V 增氧泵 电瓶静音款 黑色 https://item.taobao.com/item.htm?id=816326644864 ；止回阀 4mm×10 https://item.taobao.com/item.htm?id=998686128244 | ¥18.8 + ¥6.8（2026-12-10） | 1W；出气嘴 4mm |
| `peristaltic-pump` | 蠕动泵 | 人加购：杰恒 293KC/ZL-12V600R 硅胶管4*1# 225ml/min https://detail.tmall.com/item.htm?id=611067629562 | ¥49.7 券后（2026-12-10） | 客服：12V 2A；正反接都能转；泵管食品级 |
| `buzzer` | 蜂鸣器 |  |  |  |
| `psu-12v` | 12V 开关电源 | 明纬 LRS-100-12（12V 8.5A 102W，129×97×30mm），只在明纬授权店买 | element14 中国站 ¥112 未税（2026-12-10）；淘宝价待人核对 | 人定从 GST120A12（¥198）改为铁壳电源（人接过 220V）。配品字插座三合一 + T3.15A 慢断保险丝 + 3C 品字电源线 + 3D 打印端盖（PETG）。购物车里 GST120A12、“明纬MW-12V8A”、浩可都删掉 |
| `fuse` | 保险丝 + 保险丝座 |  |  |  |
| `dir-switch` | 四刀双掷方向开关 | AI 已加购 1 个；：MTS-402，天猫 现密斯旗舰店 https://detail.tmall.com/item.htm?id=569948798583 | ¥4.17 起（2026-12-10） | 选“12脚2档 MTS-402 开孔6mm”，不要 403（三档） |
| `control-box` | 控制盒（ABS） | AI 候选：厦门营诚 黑色 ABS 接线盒 AG1520 200×150×100 https://item.taobao.com/item.htm?id=587324845849 | 页面未显示此规格价格（2026-12-10） | 竖装 100 宽 × 200 深 × 150 高；为装下 150×100 控制板和蠕动泵 |
| `reservoir` | 水箱（带盖） | AI 候选：水杉 食品级 PP 方形桶，规格“8L黑色-正方形桶” https://item.taobao.com/item.htm?id=869043320325 | ¥11.48 包邮（2026-12-10） | 客服：长 203，含盖高 208，贴标高 156。客服确认黑色款也是食品级 |
| `net-cup` | 定植杯 + 海绵 + 吸水绳 |  |  | 人定：普通 2 寸杯 + 吸水绳（棉或尼龙，不染色） |
| `silicone-strip` | 硅胶条 |  |  |  |
| `tubing` | 食品级硅胶管 + 快插接头 |  |  |  |
| `breath-kit` | 吹气口套件 |  |  |  |
| `grommet` | 穿线孔硅胶塞 |  |  |  |
| `mdf-sealer` | 防水漆 |  |  |  |
| `xps-board` | XPS 挤塑板（冬天保温） |  |  |  |
| `velcro-dots` | 魔术贴圆片 |  |  |  |
| `aquarium-silicone` | 鱼缸硅胶 |  |  |  |
| `misc-decor` | 黑膜、网格纸、吊绳挂钩 |  |  |  |
| `bottle` | 桌边水瓶 |  |  |  |
| `nutrient` | 营养液 |  |  |  |
| `tds-ph-pen` | TDS 笔 + pH 笔 |  |  |  |
| `ph-adjust` | pH 调节液 |  |  |  |

## 其他想告诉 AI 的

- 
