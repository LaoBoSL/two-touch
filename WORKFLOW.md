# two-touch 工作流蓝图

一句话：人只管边界、验收标准和拍板；任务按大小分三档（直接做 / `/feature` / `/epic` 多工单串行），全部在本机推进，不依赖外部编排服务。

## 三层结构

| 层 | 管什么 | 放在哪 |
|---|---|---|
| 1. 规则 | 所有 Agent 共用的沟通方式、额度、派单验收、最小改动准则 | `rules/AGENTS.md`，`install.sh` 链接到各主流 CLI Agent 全局配置 |
| 2. 流程 | 三档路由；多工单档由 `planner.py` 执行选单、派单、复跑验证、提交、重试上限 | `skills/epic`、`skills/planner`、`skills/feature`、`skills/acceptance-tests`、`skills/handoff`；配合轻量子技能 `skills/grilling` 与 `skills/implement` |
| 3. 项目 | 每个仓库自己的跑测、构建、排障与部署约定 | 各目标仓库自身的 `.agents/skills/` 与 `AGENTS.md` |

## 什么时候用什么

| 手里有 | 入口 |
|---|---|
| 一句话说得清、1~2 个文件 | 当前会话直接做 |
| 单功能、中等改动 | `/feature` |
| 跨模块、≥3 张有依赖的工单 | `/epic` |
| 已有 `.scratch/<slug>/manifest.json` | 直接让 `planner` 接着推 |
| 某仓库的专属跑测或排障流程 | 该仓库自己的项目 skill / 脚本 |

## 角色与 Agent

| 角色 | Agent / 模型 | 职责 |
|---|---|---|
| 大脑 | 当前主会话（`/epic`） | 压实边界、写短 Spec、拆工单、给一次启动卡；之后不主动介入 |
| 监工 | 本地 `grok` / `pi`，skill `planner` | 调 `planner.py` 串行派单、复跑 verify、派独立验货；判据类决定和破坏性操作问用户 |
| 执行者 | `planner.py` 无头拉起的 `pi` 或 `grok`（支持环境变量 `TWO_TOUCH_EXECUTOR_AGENT` / `TWO_TOUCH_EXECUTOR_MODEL` 与工单级 `executor` 覆写），skill `implement` | 按工单写代码交卷 |
| 验货人 | 独立干净无头会话（支持 `TWO_TOUCH_REVIEWER_AGENT` / `TWO_TOUCH_REVIEWER_MODEL` 配置） | 只读 diff 和 spec 出结论，不改代码 |

## 状态放哪

| 状态 | 唯一位置 |
|---|---|
| 一个需求的 Spec、工单、队列、决策 | 仓库内 `.scratch/<slug>/`（`spec.md`、`issues/`、`manifest.json`、`decisions.md`）；`manifest.json` 之后只经 `planner.py` 改写 |
| 派单与交卷记录 | `.scratch/<slug>/dispatch_<id>.md`、`worker_<id>.log`、`review_<id>.md`、`review_<id>.json`、`verify/` |
| 验收测试冻结点 | `acceptance/` 的独立提交 sha（多工单档可写进 manifest 的 `acceptance_frozen_ref`） |
| 用户亲口定的事 | 仓库 `docs/decisions.md` 或 `.scratch/<slug>/decisions.md` |

## 维护

- 改规则：改 `rules/AGENTS.md`，已链接的 Agent 在重新加载规则后读取；新机器 clone 后跑 `./install.sh`。
- 改技能：直接修改本仓 `skills/` 下对应目录；新机器或新增技能后重跑 `./install.sh` 同步软链。
