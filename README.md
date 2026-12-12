# AI 桌面番茄（aiplant）

> 一个用 AI 管理的桌面植物系统：控温、控湿、控水、控光，种出矮生番茄（Micro-Tom）；
> 同时探索“许愿式硬件开发”——用自然语言描述需求，自动生成控制板的原理图、BOM 和固件引脚配置。

⚠️ 项目处于早期阶段（2026-12 启动）。下文标注“规划中”的命令尚未实现，完成后会更新本文件。

进度见 [docs/status.md](docs/status.md)，待办见 [docs/todo.md](docs/todo.md)。

## 项目组成

| 部分 | 目录 | 说明 | 状态 |
|---|---|---|---|
| 设计文档 | `docs/` | 总体设计、验收表、开发日志 | 进行中 |
| 模块库与供应商库 | `library/` | 可复用的模块参数和供应商数据，人和 AI 都能使用；以后拆成独立仓库 | 进行中 |
| EDA 自动化 | `hardware/eda/` | 调用嘉立创EDA专业版 CLI（`lceda-pro`）生成原理图、跑 DRC、对比网表 | 控制板原理图已生成 |
| 许愿工具 | `wish2hw/` | 自然语言 → 需求规格 → 网表 → 原理图 / 引脚配置 | 规划中 |
| 固件 | `firmware/` | ESP32 实时控制（温度、湿度、光照、水泵、安全保护） | 规划中 |
| 仿真 | `sim/` | 结露、加热功率、除湿、CO₂ 计算；以后加控制器仿真 | 进行中 |
| CAD | `cad/` | 参数化箱体布局、干涉检查、3D 预览 | 进行中 |
| 测试 | `tests/` | 可复现的测试案例 | 22 个，全部通过 |

## 系统架构

```
第3层 AI 决策层（电脑 + Claude API）  每天运行：看照片、看数据、调整配方设定值
第2层 配方层                          每个生长阶段的目标参数，AI 只能在上下限内修改
第1层 实时控制层（ESP32）             每秒运行：闭环控制 + 硬件安全保护，断网也能工作
```

详见 [docs/design.md](docs/design.md)。

## 环境要求

- Python 3.12+
- （可选，仅集成测试需要）嘉立创EDA专业版桌面客户端 ≥ 4.1.126，命令 `lceda-pro` 可用

## 安装与运行

第一次使用时，在项目文件夹里建立 Python 虚拟环境（不影响电脑上的其他 Python 程序）：

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

### 查看第 3 步设计

```powershell
.venv\Scripts\python sim\thermal.py --write
.venv\Scripts\python cad\layout.py
.venv\Scripts\python -m http.server 8765 --directory cad\out
```

然后在浏览器打开 http://localhost:8765/layout.html （3D 预览需要联网加载 three.js）。

测试命令：

```powershell
.venv\Scripts\python -m pytest -v
```

预期结果：`37 passed`（不需要硬件、API key 或 EDA 客户端；仓库里已存了嘉立创EDA 导出的网表，用来做对比）。

## 测试案例

| # | 案例 | 运行命令 | 预期结果 |
|---|---|---|---|
| 1 | 箱体布局检查：灯距、水位、屏幕放得下、开孔只在顶板等 12 项 | `.venv\Scripts\python -m pytest tests/test_layout.py -v` | 2 passed |
| 2 | 热学计算：春秋 70% / 冬天 0°C 贴 XPS 65% 不起雾、PTC 功率够、0°C 不贴 XPS 不够、一口气能到 1000ppm | `.venv\Scripts\python -m pytest tests/test_thermal.py -v` | 6 passed |
| 3 | 引脚和电源：不重复、不用启动 / PSRAM 引脚、GPIO20 不读泵栅极、IO 扩展只接输入、功率预算对得上 | `.venv\Scripts\python -m pytest tests/test_pins.py -v` | 8 passed |
| 4 | 模块库和物料清单：格式、每个数字有出处、BOM 引用存在 | `.venv\Scripts\python -m pytest tests/test_library_bom.py -v` | 2 passed |
| 5 | 装配和采购：装配步骤用到的零件数量 = BOM、每个 3D 零件都装上、故意改错能被发现 | `.venv\Scripts\python -m pytest tests/test_assembly_purchase.py -v` | 6 passed |
| 6 | 控制板连接表：器件数量 = 器件清单、每个 GPIO 接对、泵栅极经浮球联锁、大 MOSFET 经驱动芯片、电解电容极性、嘉立创EDA 原理图导出的网表和连接表逐个网络一致且 DRC 无错误 | `.venv\Scripts\python -m pytest tests/test_netlist.py -v` | 8 passed |

所有核心测试都不需要硬件、API key 或 EDA 客户端；需要 EDA 客户端的集成测试在检测不到客户端时会自动跳过。

## 文档

- [人机协作硬件开发流程](docs/process.md)：十一个步骤，每步只有一个负责方
- [项目状态](docs/status.md)
- [库规范（模块库 + 供应商库）](library/SPEC.md)
- [总体设计](docs/design.md)
- [目标验收表](docs/acceptance.md)
- [开发日志](docs/devlog.md)

## 许可

待定。
参与话题

##嘉立创EDA AI生态热身赛