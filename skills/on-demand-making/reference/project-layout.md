# 项目文件夹约定

和 aiplant 一样的布局，`scripts/project.py init` 会建好骨架。**设计数据只写在一处**，其他都由脚本生成。

```
<项目>/
├─ README.md                  给人看：这是什么、怎么跑检查
├─ docs/
│  ├─ status.md               ★ 当前步骤和每步状态（AI 每次开工先读）
│  ├─ gate-log.md             ★ 每个关口：人的原话、日期；回退记录
│  ├─ devlog.md               开发日志：做了什么、为什么这样决定
│  ├─ brief.md                第 1 步：边界问题的答案
│  ├─ design.md               第 2 步：方案
│  ├─ acceptance.md           第 2 步：验收表（每条怎么测、什么算过）
│  ├─ design-notes.md         第 3 步：每个设计为什么这样（可分多个文件）
│  ├─ refine.md               第 5 步：按真实零件改了什么
│  ├─ assembly.md             第 6 步：分步装配（最好由脚本从 assembly.yaml 生成）
│  ├─ purchase.md             第 6 步：采购表（立创 / 淘宝 / 打印 / 已有）
│  ├─ safety-checklist.md     第 6 步：通电前、联锁测试
│  ├─ review.md               第 7 步：审查记录
│  ├─ build/
│  │  ├─ arrival-check.md     第 9 步：到货清点表
│  │  └─ build-log.md         第 9 步：搭建记录（时间、步骤、实测、问题 → 处理）
│  └─ analysis.md             第 10 步：实测 vs 设计
├─ cad/
│  ├─ params.json             ★ 所有尺寸（每个数带 source）
│  └─ layout.py               参数化布局 + 干涉检查 + 3D 预览（每个项目重写）
├─ hardware/
│  ├─ bom.yaml                ★ 每样要买 / 要打印 / 已有的东西
│  └─ circuit/                有电路板时：system.yaml（引脚、功率、联锁）等
├─ library/modules/           模块库：每个模块一个 YAML，每个数带出处（可跨项目复用）
├─ order/                     下单文件夹（只在本机，加进 .gitignore）
└─ tools/
   └─ check_all.py            一键全检：按顺序跑所有生成和检查脚本
```

## `hardware/bom.yaml` 每行的字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | ✓ | 项目内唯一 |
| `name` | ✓ | 简短中文名 |
| `qty` | ✓ | 数量 |
| `why` | ✓ | 为什么要（解决什么问题）。aiplant 旧数据用 `need` 兼写 |
| `need` | ✓ | 必须满足的参数——人去找货、AI 核对都看这一栏 |
| `have` | ✓ | 人有没有：`yes` / `no` / `ask`（还没问） |
| `buy` | ✓ | `lcsc` 立创 / `taobao` 淘宝 / `print` 3D 打印 / `have` 已有 |
| `source` | ✓ | 货源：立创 C 编号 + 查询日期，或人核对过的商品页（店名、日期、链接）。aiplant 旧数据写在 `search` |
| `status` | ✓ | `todo` / `research` / `candidate` / `chosen`（chosen 必须有真实货源） |
| `measure` |  | 到货要量什么、合格范围 |

## `cad/params.json` 的写法

每个装着数字的对象都要有 `source`（或 `xxx_note`）说明这些数从哪来；人实测的写“人实测 + 日期”。
`project.py gate 3` 会列出没有来源说明的对象。
