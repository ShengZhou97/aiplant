# 库规范（模块库 + 供应商库）

> 版本：v1.1（2026-12-08 确定）

## 0. 定位与决定

| 项目 | 决定 |
|---|---|
| 目标 | 做成**以后其他项目也能用**的库，人和任何 AI（Claude、GPT 等）都能使用 |
| 位置 | 先放在 aiplant 仓库的 `library/` 目录；按独立仓库的方式组织（不引用 aiplant 其他文件），以后需要时拆成独立仓库并保留历史 |
| 公开 | 以后公开。计划数据用 CC BY 4.0，代码用 MIT（公开前最终确认） |
| 优先级 | **先把 aiplant 项目跑通**：现阶段只建数据格式和用到的条目，网页、MCP 服务器等放到后面 |
| 包含 | 模块库（电子模块）+ 供应商库（机械加工、电子采购） |

## 1. 为什么要分两层

人处理不了大量参数，很难做到准确；计算机能处理大量数据，但需要结构化、有出处的数据。所以模块库分成两层，再加一种对比报告：

| 层 | 给谁看 | 内容 | 谁写 |
|---|---|---|---|
| **详细数据** | AI / 程序 | 每个模块一个 YAML 文件：电气、接口、尺寸、性能、价格，**每个关键数字都有出处** | AI 查证后写入 |
| **总结表** | 人 | 一行一个模块：它是做什么的、关键参数一句话、价格、验证等级 | **由程序从详细数据自动生成**，不手写，保证不会和数据不一致 |
| **对比报告** | 人 | 同一功能的多个候选：相同点、不同点、各自代表的方向和取舍 | AI 生成，人选择方向 |

分工：**AI 负责准确，人负责检查和选方向。**

## 2. 目录结构（规范本身就是 `library/SPEC.md`）

```
library/
├─ README.md                 给人看：库是什么、怎么用
├─ AGENTS.md                 给 AI 看：使用规则（任何 AI 都可读）
├─ modules/
│  ├─ README.md              模块总结表（自动生成，不要手改）
│  ├─ schema.json            模块数据格式定义，CI 用它校验
│  ├─ sensor/
│  │  └─ mh-z19c.yaml
│  ├─ actuator/
│  ├─ power/
│  ├─ mcu/
│  └─ compare/               对比报告
│     └─ co2-sensor.md
└─ suppliers/
   ├─ README.md              供应商总结表（自动生成）
   ├─ schema.json
   ├─ fabrication/           机械加工：激光切割、3D 打印、CNC……
   └─ electronics/           电子元件和模块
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

## 6. 供应商库：把每次询价和下单变成一次数据采集

每个供应商一个 YAML 文件，记录**公开的店铺信息**，不记录卖家个人联系方式：

```yaml
id: example-laser-shop            # 示例
name: null
platform: taobao
url: null                         # 公开店铺页面
services: [laser_cut]             # laser_cut / 3d_print / cnc / sheet_metal / pcb / modules
materials:
  - { material: acrylic, thickness_mm: [3, 5], colors: [clear, black], source: null }
capabilities:
  min_hole_mm: null
  tolerance_mm: null
  max_size_mm: null
file_formats: [DXF]
min_order_cny: null
lead_time_days: null
```

每次询价、下单单独记录一条，CAD 自动算出的几何数据一起存下：

```yaml
quotes:
  - date: 2026-12-XX
    project: aiplant
    part: 箱体侧板
    material: acrylic_clear_5mm
    size_mm: [250, 500]
    area_mm2: null                # 由 CAD 自动计算
    cut_length_mm: null           # 由 CAD 自动计算
    holes: null
    quantity: 2
    quoted_cny: null
    paid_cny: null
    lead_time_days: null
    quality_notes: null           # 收货后填：尺寸偏差、边缘质量
```

为什么记录面积和切割长度：激光切割的价格主要由材料面积和切割长度决定。数据积累后，AI 可以根据新设计的 CAD **直接估算加工费**，也能比较不同供应商的价格和质量。

## 7. 人和 AI 怎么使用

数据用开放的纯文本格式（YAML + JSON Schema），不绑定任何一个 AI 或软件。

| 使用者 | 方式 | 阶段 |
|---|---|---|
| 人 | 自动生成的总结表、对比报告（GitHub 上直接看） | **现在** |
| 任何 AI | 读 `library/AGENTS.md`（使用规则）+ `schema.json` + YAML 文件 | **现在** |
| 程序 / CI | 格式校验、生成总结表 | **现在** |
| 人 | 可筛选的静态网页（GitHub Pages）、CSV 导出 | 以后 |
| 支持 MCP 的 AI（Claude、ChatGPT、Cursor 等） | MCP 服务器：搜索、读取、对比；写入只生成修改提案（PR），人审查后合并 | 以后 |
| 网页版 AI | `llms.txt` 索引 | 以后 |

## 8. 程序检查（CI）

- 所有 YAML 符合各自的 `schema.json`
- 总结表与 YAML 一致（重新生成后没有差异）
- 被项目 BOM 引用的模块，关键字段不能是 `null`
- 库里的文件不引用 `library/` 以外的路径（保证以后能拆成独立仓库）
