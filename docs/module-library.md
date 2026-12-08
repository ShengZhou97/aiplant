# 模块库规范

> 版本：v1（2026-12-08 确定）

## 1. 为什么要分两层

人处理不了大量参数，很难做到准确；计算机能处理大量数据，但需要结构化、有出处的数据。所以模块库分成两层，再加一种对比报告：

| 层 | 给谁看 | 内容 | 谁写 |
|---|---|---|---|
| **详细数据** | AI / 程序 | 每个模块一个 YAML 文件：电气、接口、尺寸、性能、价格，**每个关键数字都有出处** | AI 查证后写入 |
| **总结表** | 人 | 一行一个模块：它是做什么的、关键参数一句话、价格、验证等级 | **由程序从详细数据自动生成**，不手写，保证不会和数据不一致 |
| **对比报告** | 人 | 同一功能的多个候选：相同点、不同点、各自代表的方向和取舍 | AI 生成，人选择方向 |

分工：**AI 负责准确，人负责检查和选方向。**

## 2. 目录结构

```
hardware/modules/
├─ README.md                 总结表（自动生成，不要手改）
├─ schema.json               详细数据的格式定义，CI 用它校验
├─ sensor/
│  ├─ aht20-module.yaml
│  └─ mh-z19c.yaml
├─ actuator/
├─ power/
├─ mcu/
└─ compare/                  对比报告
   └─ co2-sensor.md
```

## 3. 详细数据格式（给 AI）

```yaml
id: mh-z19c                       # 唯一标识，小写加连字符
name: MH-Z19C 红外 CO₂ 传感器模块
category: sensor
function: 测量空气中的 CO₂ 浓度    # 一句话，总结表会用
verify_level: L1                  # L0 待核实 / L1 有官方资料 / L2 已计算校核 / L3 实物验证

electrical:
  supply_voltage: { min: null, max: null, unit: V, source: null }   # 查不到就留空，不猜
  current_avg:    { value: null, unit: mA, source: null }
  logic_level:    { value: null, unit: V, source: null }

interface:
  protocols: [UART, PWM]
  pins:
    - { name: Vin, type: power }
    - { name: GND, type: ground }
    - { name: TX,  type: uart_tx }
    - { name: RX,  type: uart_rx }
  connector: { type: null, pitch_mm: null, source: null }

mechanical:                        # CAD 直接使用
  size_mm: { x: null, y: null, z: null, source: null }
  mounting_holes: []
  keep_out: null                   # 比如传感器进气口前方不能遮挡

performance:
  range:     { min: null, max: null, unit: ppm, source: null }
  accuracy:  { value: null, source: null }
  response_t90_s: { value: null, source: null }
  warmup_s:  { value: null, source: null }

environment:
  operating_temp_c: { min: null, max: null, source: null }
  operating_rh:     { min: null, max: null, source: null }
  condensing_ok: null              # 密封高湿环境里很重要

software:
  driver: null                     # 推荐的 Arduino / ESP-IDF 库
  notes: []                        # 初始化、校准注意事项

sourcing:                          # 购买记录，可以有多条
  - platform: taobao
    shop: null
    url: null
    price_cny: 150
    price_type: quoted             # quoted 页面标价 / paid 实付
    date: 2026-12-08
    checked_by: human              # 价格是谁核实的

alternatives:                      # 可替代的模块及差异
  - id: scd41-module
    differences: [测量原理不同（光声）, 体积更小, 价格更高]

known_issues: []
used_in: [aiplant]
sources:                           # 资料清单，上面各字段的 source 引用这里
  datasheet: null
```

（上面是格式示例。字段值为 `null` 表示还没查证，不代表真实参数。）

### 准确性规则

1. **关键数字必须有 `source`**：数据手册链接、商品页链接，或“实测”。没有出处的数字不能写入
2. **查不到就留 `null`**，总结表里显示为“待核实”。不能用记忆或估算填写（教训：C2913202 型号记错、CO₂ 传感器价格估错）
3. **区分“标价”和“实付”**，并记录日期，价格会变
4. **商品页参数和数据手册冲突时**，两个都记录，并在 `known_issues` 里写明
5. **实物验证后升级为 L3**：搭建成功后，用到的模块从 L1 / L2 升级为 L3，并记录用于哪个项目

## 4. 总结表格式（给人）

由程序从 YAML 自动生成：

| 模块 | 做什么 | 关键参数 | 价格 | 验证 | 用于 |
|---|---|---|---|---|---|
| MH-Z19C | 测 CO₂ 浓度 | 红外原理，UART | ¥150（标价，2026-12-08） | L1 | aiplant |

## 5. 对比报告格式（给人选方向）

同一功能有多个候选时，AI 生成对比报告。**重点不是挑出“最优”，而是讲清楚每个选择代表什么方向**，因为往往各有优劣，没有最优解。

```markdown
# CO₂ 传感器对比

## 相同点
- 都是真正测量 CO₂ 的传感器（不是 eCO₂ 推算）
- ...

## 不同点（只列对本项目有影响的）
| 维度 | 方案 A | 方案 B | 对本项目的影响 |
|---|---|---|---|

## 代表的方向
- 选 A：更便宜、资料多 → 适合“先做出来”
- 选 B：更小、更准 → 适合“做精致”，但超预算

## AI 的建议和理由
（供参考，最终由人选择）

## 待核实
- ...
```

## 6. 程序检查（CI）

- 所有 YAML 符合 `schema.json`
- 总结表与 YAML 一致（重新生成后没有差异）
- 被项目 BOM 引用的模块，关键字段不能是 `null`
