# 项目状态

流程定义见 [process.md](process.md)。待办见 [todo.md](todo.md)。

| # | 步骤 | 负责 | 状态 | 说明 |
|---|---|---|---|---|
| 1 | 头脑风暴 | 人 + AI | ✅ | 2026-12-08 |
| 2 | 确定方案 | 人 | ✅ | [design.md](design.md) v1.3：单株 Micro-Tom 桌面箱 + 屏幕与关怀，预算约 600 元（可略超） |
| 3 | 设计 | AI | 🟡 草案 v0.4.2 | [step3-design.md](step3-design.md)；展示盒（内径 25×25×60）不加任何板子，右侧贴窄高控制盒（一体），暖风 PTC 加热，蠕动泵补水 / 换液 |
| 4 | BOM 与模块选型 | AI | 🟡 草案 | [step4-bom.md](step4-bom.md)；BOM 46 行，模块库 19 个；人已选 MH-Z19C / 2.4 寸竖装 / XIAO 摄像头；淘宝价格待人核对 |
| 5 | 按真实模块优化设计 | AI | 🟡 草案 | [step5-optimize.md](step5-optimize.md)；浮球改串栅极、PTC / 加热垫换大电流 MOSFET（第 6 步改为能手焊的 UCC27517A + AOD4184A）、加 PCF8574、引脚调整、屏幕竖装；16 个测试通过 |
| 6 | 装配与采购资料 | AI | 🟡 草案 | [step6-assembly.md](step6-assembly.md)；23 步装配说明 + 爆炸图动画、采购清单、嘉立创器件表、安全检查表；装配零件和 BOM 数量一致（程序检查通过）；控制板原理图已在嘉立创EDA 生成（84 个器件、54 个网络，和连接表逐个网络一致，DRC 0 错误）+ 接线表；原理图按功能块重画；控制板 PCB 已画（150×100mm 两层，全部布通、DRC 0 错误、网表一致，Gerber 已导出），待人下单 |
| 7 | 人工审查 | 人 | 🟡 进行中 | 物理设计审查中：[review-physics.md](review-physics.md)；已定冬天按 0°C、贴可拆 XPS |
| 8 | 下单 | 人 | ✅ | 2026-12-17 控制板 PCB（嘉立创，2oz，底面照片丝印）和元件（立创商城）已下单；展示盒、电源等淘宝件已陆续到货；种子已提前买 |
| 9 | 搭建与反馈 | 人 | 🟡 开始 | 2026-12-17 起：计划 [step9-build.md](step9-build.md)，到货清点 [build/arrival-check.md](build/arrival-check.md)，记录 [build/build-log.md](build/build-log.md) |
| 10 | 数据分析与设计比对 | AI | ⬜ | |
| 11 | 验收确认 | 人 | ⬜ | |
