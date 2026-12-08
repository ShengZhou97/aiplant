# 开发日志

按日期倒序记录：做了什么、为什么这样决定、遇到了什么问题。AI 辅助完成的部分如实注明。

---

## 2026-12-08 · 种子采购

- 已下单：**Micro-Tom 10 粒**，**金丝雀矮小番茄 20 粒**
- 两个品种可以做对照：同一套环境和配方，比较株高、开花时间、坐果数和果实甜度
- 计划：每个品种先播 4–5 粒，其余留作补种或第二批（错开 2–3 周）
- 发芽需要 20–28°C，室温约 10°C，需要加热垫或找温暖位置，并加透明罩保湿
- 播种当天起每天拍照，记录发芽日期（对应验收表 C1）

---

## 2026-12-08 · 建仓库 + 嘉立创EDA 自动化最小验证

**做了什么**

- 建立仓库骨架：README、总体设计、目标验收表、开发日志
- 在 Claude Code 协助下，用嘉立创EDA专业版 CLI（`lceda-pro` 4.1.126，半离线模式，无头窗口）
  跑通了“选器件 → 放置 → 按连接表连线 → 网表 / DRC / BOM”这条最小链路。
  脚本在 `hardware/eda/poc/`，输出在 `hardware/eda/poc/results/`

**验证电路**（验证用，不是最终设计）：ESP32-S3 模组 + AHT20 温湿度传感器（I²C）+ AO3400A MOS 管（加热器开关）

| 步骤 | 脚本 | 结果 |
|---|---|---|
| 1 创建工程和原理图 | `01_env_and_project.js` | ✅ 工程 `aiplant-poc`，保存在 `文档/LCEDA-Pro/projects/` |
| 2 器件选型 | `02_search_devices.js` | ⚠️ `batchSearchDevices` 报错（`result.lists is not an array`，推测和未登录 / 半离线有关）；✅ `getByLcscIds` 按立创 C 编号精确取到了全部 3 个器件 |
| 3 放置器件 | `03_place_components.js` | ✅ `SCH_SourcePrimitiveComponent.add` 放置成功，`SCH_SourcePin.getGeometry` 返回全部引脚的编号、名称和坐标 |
| 4 连线 + 检查 + 导出 | `04_connect_and_check.js` + `04_args.json` | ✅ 给每个引脚画一段带网络名的短导线，同名网络自动连通。网表 6 个网络**全部与连接表一致**；DRC **0 个 error**；BOM 正确列出 3 个器件和立创编号 |

**DRC 警告（共 18 条 warn，0 error）及原因**

- `OBJECTOUTSIDESHEET`：放置坐标在图纸范围外 → 后续按图纸尺寸计算放置坐标
- `CHECKFLOATPIN`：ESP32 未使用的 IO 悬空 → 符合预期，后续给未用引脚标注“不连接”（`SCH_SourcePin.setNoConnect`）
- `SHOWDANDLING`：`HEATER_SW` 网络只连了 MOS 管的漏极 → 符合预期，验证电路里没有放负载接线端子

**发现与决定**

1. **模块库用立创 C 编号锁定型号，不用模糊搜索。** 实测中，我原以为 C2913202 是 ESP32-S3-WROOM-1-N8R8，
   查回来实际是 **N16R8**。说明型号必须用工具查证并记录在模块库里，不能凭记忆。
2. **连线方式选“带网络名的短导线”**：不需要计算器件之间的走线路径，脚本简单、结果稳定。
   网表导入（`SCH_Netlist.setNetlist`）这条路线暂未验证，它要求器件能绑定库，留作对比实验。
3. **测试分层**：网表、BOM 这类输出可以存成预期文件，核心测试不依赖 EDA 客户端；
   调用客户端的集成测试，在检测不到 `lceda-pro` 时自动跳过。

**补充：工程文件入库**

- 嘉立创EDA 在半离线模式下把工程建在 `文档/LCEDA-Pro/projects/`，不在本仓库。为方便评委直接打开，
  已把工程复制到 `hardware/eda/aiplant-poc/`（`.eprj3` 文件夹格式，全部是文本，适合 git 管理）
- 发现与 API 文档不一致的地方：文档说 `createProject` “不初始化任何文档”，实际客户端自动建了
  默认原理图 `Schematic1_1`（归属 Board1）、`PCB1` 和 `Panel1`；我的脚本又另建了一张 `Schematic1`
  → 用 `05_cleanup_empty_schematic.js` 删除了空的 `Schematic1_1`。以后脚本应直接使用默认原理图，不再另建
- 副作用：现在保留的 `Schematic1` 不归属 Board1（`board` 为空），以后从原理图同步到 PCB 前需要先处理归属
- 另一个坑：用 `lceda-pro open --path` 打开工程的无头会话**不会自动加载工程**，需要在脚本里调用
  `dmt_Project.openProject(uuid)`。前两次尝试因此失败，第三次成功

**下一步**

- 把这次验证中手写的“连接表”改为由模块库 YAML 自动生成
- 修正放置坐标，并给未用引脚加“不连接”标记，目标是 DRC 0 warning
- 将验证脚本整理成可重复运行的集成测试
