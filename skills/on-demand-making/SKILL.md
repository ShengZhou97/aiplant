---
name: on-demand-making
description: 按需造物：人给一句需求（例如“做一个自动浇花的小设备”“桌上种番茄的箱子”），AI 按 11 步流程从想法讨论、设计、选型、装配和电路板、采购资料，一直带到人搭建和验收；每一步有固定产出物和“能进下一步”的关口，人在关口拍板。用于定制家用小设备、小硬件、带电路板和 3D 打印件的 DIY 项目，或继续一个已有 docs/status.md 的这类项目。Use when the user wants to design and build a small custom home device / hardware gadget step by step with AI.
---

# 按需造物：从一句需求到做出来的小设备

这套流程是从 aiplant（桌面水培番茄箱，2026-12）真实做出来的经验整理的：哪一步谁负责、交什么文件、怎么算过关、哪里容易出错。
人是拍板和动手的一方，**常常是新手**；AI 负责查资料、设计、出图、写检查脚本、带着人一步一步做并记录。

## 开工前先做三件事

1. **找项目状态**：读 `docs/status.md`。有就从里面写的“当前步骤”继续；没有就是新项目，运行
   `python <本 skill 目录>/scripts/project.py init <项目文件夹> --name "<设备名>"` 建骨架（只建不存在的文件，不覆盖）。
2. **读规矩**：[reference/rules.md](reference/rules.md)。这些是硬规矩，每一步都适用。
3. **读当前这一步的说明**：`steps/NN-*.md`（下面的表）。只读当前这一步的，做完再读下一步的。

## 11 步

| # | 步骤 | 负责 | 说明文件 | 必须交的东西 |
|---|---|---|---|---|
| 1 | 想法讨论 | 人 + AI | [steps/01-brief.md](steps/01-brief.md) | `docs/brief.md`（边界问题的答案） |
| 2 | 定方案 | **人** | [steps/02-plan.md](steps/02-plan.md) | `docs/design.md`、`docs/acceptance.md` |
| 3 | 设计 | AI | [steps/03-design.md](steps/03-design.md) | `cad/params.json`、设计说明、布局检查、计算 |
| 4 | BOM 与选型 | AI | [steps/04-bom.md](steps/04-bom.md) | `hardware/bom.yaml`、模块库、对比报告 |
| 5 | 按真实零件改设计 | AI | [steps/05-refine.md](steps/05-refine.md) | 改过的设计 + `docs/refine.md` |
| 6 | 装配、电路板、采购资料 | AI | [steps/06-make-files.md](steps/06-make-files.md) | 装配说明、原理图 / PCB、采购表、安全检查表 |
| 7 | 人工审查 | **人** | [steps/07-review.md](steps/07-review.md) | `docs/review.md`（审查记录） |
| 8 | 下单 | **人** | [steps/08-order.md](steps/08-order.md) | 下单文件夹、实付价回填 |
| 9 | 搭建 | **人**（AI 带着做、记录） | [steps/09-build.md](steps/09-build.md) | `docs/build/build-log.md`、到货清点表 |
| 10 | 数据分析、和设计对比 | AI | [steps/10-analysis.md](steps/10-analysis.md) | `docs/analysis.md` |
| 11 | 验收 | **人** | [steps/11-accept.md](steps/11-accept.md) | 验收表每条都有结论 |

文件放哪里见 [reference/project-layout.md](reference/project-layout.md)；空白模板在 `templates/`。

## 每一步都按这个循环走

1. **说清楚这一步要干什么**：用一两句大白话告诉人，这一步做完会交出什么、需要人给什么（尺寸、照片、选择）。
2. **先要信息，再动手**：这一步需要人提供的东西（实物尺寸、手上有什么、预算、照片），先列成清单问人。不要先做再返工。
3. **做**：按 `steps/NN-*.md` 做；每个数字写来源；查不到的标“待查”并写清怎么量（见规矩 1）。
4. **自查**：跑关口检查
   `python <本 skill 目录>/scripts/project.py gate <N> --project <项目文件夹>`，
   项目有 `tools/check_all.py` 就再跑一次 `python tools/check_all.py`。有 ❌ 先修，不要带着 ❌ 去找人。
5. **“理一遍”**：把这一步的结果整理成人能看懂的样子——一张总结表 + 图（3D、俯视、示意图）+ 还没定 / 待查的清单。
6. **关口**：把这一步说明文件里的“关口清单”逐条列给人，让人拍板。
   - AI 负责的步骤：检查脚本全过 + 人看过总结说“可以”。
   - 人负责的步骤（2、7、8、9、11）：必须等人亲口确认。
7. **记录**：人确认后，把人的原话和日期写进 `docs/gate-log.md`（格式见模板），`docs/status.md` 这一步改成 ✅，`docs/devlog.md` 记这一步的决定和原因。**只有人明确说了才记 ✅，不替人签字。**
   这一步里如果人指出了 AI 没发现的错、或者返工了，顺手在 `docs/score-record.yaml` 记一条（写出处），打分要用。
8. **进下一步**：读下一步的说明文件。

## 打分

满分 100，目标 90，标准见 [reference/scoring.md](reference/scoring.md)。随时可以跑
`python <本 skill 目录>/scripts/score.py --project <项目文件夹>` 看现在多少分、扣在哪、怎么拿回来。
人问“现在做得怎么样”时就跑它；第 11 步验收时让人确认 `docs/score-record.yaml` 后再跑一次。

人随时可以说“回到第 N 步”。后面发现前面的错，按 [reference/rules.md](reference/rules.md) 第 4 节的回退规则退回去改，改完从那一步往下重跑检查。

## 绝对不能做的

- **不下载、不付款、不下单、不登录人的账号**：AI 只准备下单文件夹和配单表，按钮由人按。
- **不绕过验证码、不批量抓购物网站**：淘宝等由人正常浏览，把页面或尺寸交给 AI。
- **不猜数字**：查不到就写“待查”+ 怎么量，绝不用记忆或估算冒充事实。
- **不在人没开口时 commit**：人说“提交 / git 一下”才提交，提交信息写清时间和做了什么。
- **不拿安全换好看**：220V、碰到水和食物、发热、电池，安全永远排第一。

## 和人说话的方式

- 全程中文、大白话；专业词第一次出现时解释一句。
- 人问“X 可以吗”：先答可不可以和为什么，再给建议。
- 有取舍时给 2–3 个选项，每个写清代价，推荐放第一个，让人一句话就能定。
- 每加一个零件，第一句先说它解决什么问题。
- 人提出的担心（安全、健康、好不好看）先给证据和选项，由人定。

## 这套 skill 里有什么

| 文件 | 用途 |
|---|---|
| `steps/01…11-*.md` | 每一步：输入、产出、AI 做什么、人做什么、关口清单、这一步常见的坑 |
| `reference/rules.md` | 硬规矩（来源、立创优先、先问人、先量再做、回退……） |
| `reference/pitfalls.md` | aiplant 踩过的七类坑和对应的检查点 |
| `reference/project-layout.md` | 项目文件夹的约定（每个文件放哪、谁写） |
| `templates/` | status、brief、design、acceptance、bom、params、gate-log、build-log、review、score-record 的空白模板 |
| `scripts/project.py` | `init` 建项目骨架；`gate N` 检查第 N 步能不能过；`status` 看总进度 |
| `scripts/score.py` | 给项目打分（满分 100），列出扣分和怎么拿回来 |
| `selftest/` | 自测：设计 AI 和模拟的人对话，从一句需求跑到第 N 步，检查关口、埋的坑、守没守规矩（给维护 skill 的人用，做项目时不用读） |
| `reference/scoring.md` | 评分标准：6 个维度 13 项，哪些自动算、哪些人工记 |
