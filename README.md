# 按需造物：和 AI 一起做小设备，以桌面番茄箱（aiplant）为例

**中文** | [English](README.en.md)

> 这是一套人和 AI 合作做硬件的流程：人在电脑上提需求、拍板，再动手做；AI 查资料、设计、写固件、出图。
> 图里的 aiplant 是用它做的第一个例子：一台照顾番茄的桌面种植箱，控温、控水、控光、换气，种矮生番茄（Micro-Tom）。

**网站：<https://shengzhou97.github.io/aiplant/>**（流程、3D 模型、实验记录，中英文）

[![整机渲染图，番茄植株是示意](docs/img/site/hero.jpg)](https://shengzhou97.github.io/aiplant/)

⚠️ 正在做第 9 步“搭建”（2026-12 启动），还没有整机连续运行过。最新进展看[搭建记录](docs/build/build-log.md)，待办见 [docs/todo.md](docs/todo.md)。

## 项目组成

| 部分 | 目录 | 说明 | 状态 |
|---|---|---|---|
| 设计文档 | `docs/` | 总体设计、流程、验收表、搭建记录 | 进行中 |
| 按需造物 skill | `skills/on-demand-making/` | 把整个流程做成 AI 能照着执行的步骤，带关口、评分和自测 | 可用，自测还没走完全程 |
| 模块库与供应商库 | `library/` | 可复用的模块参数和供应商数据，每个数都有出处 | 进行中 |
| 电路 | `hardware/` | 控制板连接表、原理图、PCB；通过嘉立创EDA专业版命令行生成 | 控制板已焊好并上电 |
| 固件 | `firmware/` | ESP32-S3：控制板（控制 + 安全保护）和小鸟（摄像头、语音） | 台架测试中 |
| CAD | `cad/` | 参数化箱体布局、打印件、干涉检查、3D 装配动画 | 打印和装配中 |
| 仿真 | `sim/` | 结露、加热功率、除湿、CO₂ 计算 | 可用 |
| 实测 | `measure/` | 传感器测试的原始数据、实验记录网页、实时数据网页 | 进行中 |
| 电脑端 | `pc/` | 每天看照片和数据、调整设定值 | 只有需求 |
| 测试 | `tests/`、`tools/check_all.py` | 自动测试和一键全检 | 见下面 |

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

预期结果：全部通过（不需要硬件、API key 或 EDA 客户端；仓库里已存了嘉立创EDA 导出的网表，用来做对比）。

一键全检（所有检查 + 测试，约 2 分钟）：

```powershell
.venv\Scripts\python tools\check_all.py --check
```

### 更新网站

网站由 GitHub Pages 从 main 分支根目录发布，页面是生成的，不要手改：

```powershell
.venv\Scripts\python tools\workflow_page.py
.venv\Scripts\python tools\site_page.py
```

流程页改 `docs/workflow.md`（英文 `docs/workflow.en.md`），首页改 `tools/site_page.py` 里的文字。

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

- [完整流程和踩坑复盘](docs/workflow.md)（[English](docs/workflow.en.md)）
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