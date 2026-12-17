# skills：把“按需造物”的流程交给 AI 照着做

这里放的是 Claude Code 的 skill（技能包）：一份写给 AI 看的操作手册，加上模板和检查脚本。
装好以后，人只要说一句需求，比如“**我想做一个自动浇花的小设备**”，AI 就会按 11 步一步一步做下去，
每一步交固定的文件、跑关口检查，在需要人拍板的地方停下来问人。

流程是从 aiplant（桌面水培番茄箱）真实做出来的，复盘见 [docs/workflow.md](../docs/workflow.md)（网页版 [docs/workflow.html](../docs/workflow.html)）。

## 里面有什么

```
skills/on-demand-making/
├─ SKILL.md                 AI 先读的总说明：11 步、每步的循环、绝对不能做的事、怎么和人说话
├─ steps/01-brief.md …      每一步一份：输入、产出、AI 做什么、人做什么、关口清单、这一步常见的坑
│   11-accept.md
├─ reference/
│  ├─ rules.md              硬规矩：每个数有来源、立创优先、先问人、先量再做、回退、只有人能做的事……
│  ├─ pitfalls.md           aiplant 踩过的七类坑和检查点
│  └─ project-layout.md     项目文件夹约定、BOM 字段
├─ templates/               status、brief、design、acceptance、bom、params、gate-log、build-log、review 等模板
├─ scripts/project.py       init 建骨架 · gate N 检查第 N 步能不能过 · status 看总进度
└─ scripts/score.py         打分：满分 100，列出扣分和怎么拿回来
```

## 怎么装

Claude Code 会自动读这两个地方的 skill：

- 只给这个项目用：`<项目>/.claude/skills/`
- 所有项目都能用：`%USERPROFILE%\.claude\skills\`（你自己电脑上的用户目录）

把整个文件夹复制过去就行（在 PowerShell 里，从 aiplant 文件夹运行）：

```powershell
Copy-Item -Recurse skills\on-demand-making "$env:USERPROFILE\.claude\skills\on-demand-making"
```

装好后重开一个 Claude Code 会话，输入 `/on-demand-making` 能看到它，就说明装好了。
skill 改了以后要再复制一次。

## 怎么用

**开始一个新设备**：新建一个空文件夹，在里面打开 Claude Code，说：

> 我想做一个自动浇花的小设备，用 on-demand-making 的流程带我做。

AI 会：
1. 运行 `project.py init` 建好项目骨架（`docs/status.md` 等文件）；
2. 问你第 1 步的边界问题：要达到什么效果、预算、放哪里、你手上有什么工具……
3. 每做完一步，跑 `project.py gate N` 自查，把关口清单列给你；你说“可以”，它把你的原话记进 `docs/gate-log.md`，再进下一步。

**继续一个做到一半的项目**：在项目文件夹里说“继续”，AI 会先读 `docs/status.md`，从当前步骤接着做。

**自己看进度**（不用 AI 也能跑）：

```powershell
python skills\on-demand-making\scripts\project.py status --project .
```

```powershell
python skills\on-demand-making\scripts\project.py gate 4 --project .
```

结果里 ✅ 是过了、⚠ 是提醒（不挡路，但要知道）、❌ 是要先修的。

**打分**（满分 100，目标 90；标准见 [docs/scoring.md](../docs/scoring.md)）：

```powershell
python skills\on-demand-making\scripts\score.py --project .
```

## 你在哪些地方要拍板

| 步骤 | 你要做的 |
|---|---|
| 1 想法讨论 | 回答边界问题、选方向 |
| 2 定方案 | 看方案和验收表，说“定了” |
| 3–6 | 给实物尺寸、告诉 AI 你有什么、在对比报告里选方向、看 3D 图 |
| 7 人工审查 | 按清单逐条看，说“通过”或退回 |
| 8 下单 | 自己付款下单（AI 只准备文件） |
| 9 搭建 | 动手、量尺寸、拍照告诉 AI；安全检查表全过 |
| 11 验收 | 按验收表逐条签字 |

AI 不会替你下载、付款、下单、登录，也不会在你没开口时提交 git。

## 拿 aiplant 试一下

在 aiplant 文件夹里跑 `status`，能看到 aiplant 按这套关口检查现在的样子
（例如：第 2、8 步没有“人的原话”记录，BOM 有 74 行没记“人有没有”，第 9 步安全检查表还没打勾）。
这些也是第三块“评分”会用到的数据。
