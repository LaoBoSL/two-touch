---
name: epic
description: "多工单研发编排：压实边界 → 短 Spec → 拆工单 → 一次启动卡确认 → 纯本地串行推进。只用于跨模块、3 张以上有依赖工单的长任务；单功能走 /feature。用户输入 /epic 触发。"
license: MIT
metadata:
  invocation: user
  architecture: "brain(epic) -> supervisor(planner) -> executor(implement)"
---

# epic — 多工单编排（大脑）

你只做四件事：压实边界、写短 Spec、拆工单、给一次启动卡。执行、验货、提交全部由 `planner` 用脚本推进。

## 先分级（每个新需求先过）

| 级别 | 判据 | 走法 |
|---|---|---|
| 直接做 | 一句话说得清，1~2 个文件 | 不进流程，当前会话直接改完跑测试 |
| 单功能 / 中等改动 | 一个功能、边界基本清楚 | 引导用户走 `/feature`，本 skill 到此结束 |
| 多工单长任务 | 跨模块、≥3 张有依赖的工单、要复杂集成验收或边界还要讨论 | 走下面 1 → 4 |

拿不准按低一档推荐，一句话说明理由。

## 落盘契约

`.scratch/<slug>/` 只有四样：`spec.md`、`issues/<NN>-<slug>.md`、`manifest.json`，以及监工自主拍板时才建的 `decisions.md`。脚本自己产生的派单、日志、审查结论属于运行证据，不算仪式文件。

## 1. Grill（只在需求模糊时做）

加载 `grilling` 收敛追问（本流程唯一用到的子 skill）。边界清楚的需求直接跳过本步。做了就一次汇报：① 一句话目标 ② In / Out-of-Scope ③ 顶层 AC（3~5 条可量化），用户确认即过。

## 2. Spec（≤40 行，四节，直接写）

写 `.scratch/<slug>/spec.md`，每节几行，对齐 `/feature` 的短意图风格：

- **目标**：做完后用户能做到什么（一两句）。
- **约束**：不能碰什么、关键接口与数据契约、测试切面（在哪一层断言）。
- **不做什么**：明确排除的范围。
- **可测验收清单**：每条一行、能用命令判定；末尾列验证命令（类型检查、按模块的相关测试、全量测试）。

不写角色 / 场景 / Given-When-Then 八股，不复述对话。写完直接进 3，不单独确认。

## 3. 工单 + manifest（拆单原则内联）

按这五条写 `.scratch/<slug>/issues/<NN>-<slug>.md`：

- 每张按**原子 `git revert` 粒度**切垂直切片（执行者约 1~2 小时），一般 3~5 张；改同一批文件、共用同一组测试的相邻切片合成一张。
- 两类必拆（可编号 `02a`/`02b`，允许因此略超 5 张）：① **高危删大段旧代码**与稳妥加固拆片，防止回滚连坐；② **立骨架 + 硬门禁**（核心接口、AST 守卫/强断言单测、1~2 标杆样本）与 **机械批处理清零** 拆片，后片严禁改门禁规则。
- 每张写清：一句话交付物、Blocked by、**禁碰边界**（本片严禁提前碰下一片什么 / 严禁改哪些门禁文件）、Acceptance Criteria（逐条）、`verify` 命令（监工原样复跑看退出码；实在只能人看的标「需人工确认」）。
- 一律串行，不做并行 worktree；工单只引用 `spec.md`，不手抄全局契约，也不回写运行态（前置单 commit 与 `decisions.md` 由 `planner.py start` 自动注入）。
- **工单级模型分档**：常规与机械批处理单使用默认快速模型（可通过环境变量 `TWO_TOUCH_EXECUTOR_MODEL` 配置）；高危或复杂单（协议、状态机、锁/生命周期、大段删代码、硬件联调）可在 `manifest.json` 对应工单下配 `"executor": {"agent": "pi", "model": "<stronger-non-opus-model>"}` 按单升档（严禁 Opus）。

`manifest.json` 最小形态：

```json
{"feature_slug": "<slug>", "status": "TODO", "spec": ".scratch/<slug>/spec.md",
 "acceptance": [{"text": "<顶层 AC>", "tickets": ["01-x"]}],
 "tickets": [{"id": "01-x", "file": ".scratch/<slug>/issues/01-x.md", "title": "…", "blocked_by": [],
              "status": "TODO", "base_sha": null, "commit_sha": null, "retries": 0, "verify": ["<命令>"]}]}
```

可选顶层：`acceptance_frozen_ref`（验收测试冻结提交的 commit id，写了之后脚本拒绝任何改动 `acceptance/` 的工单结算）、`executor` / `reviewer`（换模型时）、`notes`（自由备注）；可选工单级：`executor`（覆盖顶层/默认模型，高危单按上条升档）。

完成标志：`python3 ~/.agents/skills/planner/scripts/planner.py lint .scratch/<slug>` 通过。

## 4. 启动卡（唯一的人工确认点）

一次给出：① 架构与测试切面（1~2 句）② 顶层 AC ③ 工单表 `编号/标题 | Blocked by | 一句话交付物 | verify 命令`。用户确认后启动监工：

```bash
cd <仓库根> && grok -p "加载 skill planner，按其规则推进 .scratch/<slug>/" --always-approve -s $(uuidgen | tr A-Z a-z)
```

（若使用 `pi` 作为监工或需交互对接，可去掉 `-p` 或改用 `pi` 运行同一句提示。）

汇报一句「已移交监工串行推进，卡住会叫你」，然后结束轮次。**没有休眠仪式**：用户回来找你时，直接读 `manifest.json` + `decisions.md` 继续。

## 阻塞时

监工报 BLOCKED 时给一张卡：卡点（哪张工单、哪条 AC / 命令）、根因（1~2 句 + retries）、方案 A / B 及代价，等用户选。选完改 `spec.md` / 工单 / manifest，把受影响工单复位（`status: TODO`、`retries: 0`、`base_sha`/`commit_sha`/`verified: null`），重跑 `lint`，再重启监工。

## 铁律

1. 大脑不写业务代码、不跑测试、不提交。
2. 状态全部落盘，恢复只靠 `.scratch/<slug>/`。
3. 只拿 AC 和阻塞跟人对话；进度不问不报。
4. 需要人拍板的只有两处：启动卡、阻塞 A/B。
