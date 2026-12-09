<div align="center">

# two-touch

**极简、高信噪比的本机 AI 研发工作流 —— 保护人类注意力，让脚本而不是嘴去卡质量门禁。**

[English](README.md) | 简体中文

[![CI](https://github.com/LaoBoSL/two-touch/actions/workflows/ci.yml/badge.svg)](https://github.com/LaoBoSL/two-touch/actions/workflows/ci.yml)
![3-Tier Routing](https://img.shields.io/badge/routing-3_tiers-111827?style=flat-square)
![Frozen Acceptance](https://img.shields.io/badge/acceptance-hook_%2B_git_locked-dc2626?style=flat-square)
![Pure Local](https://img.shields.io/badge/runtime-pure_local-0f766e?style=flat-square)
![Stdlib Only](https://img.shields.io/badge/planner.py-Python_3.9%2B_stdlib-2563eb?style=flat-square)
![MIT License](https://img.shields.io/badge/license-MIT-64748b?style=flat-square)

[设计理念](#设计理念) · [三档路由](#三档路由) · [双核心流程全景](#双核心流程全景) · [两道硬门禁](#两道硬门禁) · [30 秒上手](#30-秒上手) · [我们故意不做什么](#我们故意不做什么)

</div>

---

大多数 AI 研发工作流最终死于两件事：**人类每天在确认弹窗和切终端中被榨干注意力**，以及**AI 顺手改测试去凑绿灯**。

`two-touch` 把整套协作压缩到本机、纯文本和确定性脚本上：人只定三件事——**做什么、怎样算做完、遇到岔路怎么选**；剩下的写测试、写代码、复跑验证、独立审 diff、清场提交，全由 Agent 与硬门禁脚本接力完成。

## 设计理念

1. **人类注意力按次预算**：常规需求全程最多打扰你 **2 次**（确认意图与冻结测试 → 看最终结果）；拒绝无休止的计划审批和进度播报。
2. **验收测试先物理冻结**：由**看不到实现**的隔离会话先写黑盒测试并锁进 `acceptance/`，实现阶段 Hook + `git diff` 双重防篡改，堵死 AI 改测试凑通过。
3. **能用脚本判定的不交给模型**：队列状态、命令退出码、提交前 Git tree 防漂移、3 轮熔断清场全部由零依赖的 [`planner.py`](skills/planner/scripts/planner.py) 强校验——**模型的自述不当证据**。

---

## 三档路由

> 别用大炮打蚊子。先看改动大小，再决定进哪一档。

| 档位 | 适用场景 | 触发方式 | 人类出场 | 核心护城河 |
|---|---|---|---|---|
| **一档 · 直接做** | 一句话说得清、1~2 个文件 | 直接提需求（不用命令） | **1 次**（看结果） | 全局编码准则（Ponytail）最小改动 |
| **二档 · `/feature`** | **单功能 / 中等改动（日常 80% 主力）** | `/feature <需求>` | **2 次** | 短意图 + 隔离会话冻结验收测试 + 干净上下文独立审查 + 踩坑回写 |
| **三档 · `/epic`** | 跨模块、≥3 张有依赖的工单长任务 | `/epic <需求>` | **2 次**（阻塞才叫人） | 短 Spec + `planner.py` 纯本地串行硬门禁 + 3 轮自愈自动 `git stash` 清场 |

---

## 双核心流程全景

### 二档 · `/feature`（单功能日用主力闭环）

```text
  你说需求 ──▶ 1. 写短意图 (specs/<日期>-<短名>.md，5~15 行)
                     │
                     ▼  当前会话自动拉起隔离会话（ACCEPTANCE_UNLOCK=1，无推理历史）
               2. 生成黑盒验收测试 (acceptance/) 并跑出预期红灯
                     │
                     ▼  ◀── [第 1 次确认] 你扫一眼意图与测试清单，单独 commit 冻结
               3. 默认不中断直接实现（Hook 物理拦截对 acceptance/ 的写入）
                     │
                     ▼
               4. 防绕过校验 (git diff <冻结sha> -- acceptance/ 必须为空)
                  + 干净上下文独立审查 diff（禁 Opus）
                  + 意图末尾追加 3~5 行实现记录 & 长期踩坑回写 AGENTS.md
                     │
                     ▼  ◀── [第 2 次确认] 收最终报告
```

### 三档 · `/epic` + `planner`（多工单硬门禁流水线）

```text
  你说大需求 ──▶ 大脑 (/epic)
                     │ 仅需求模糊时追问；边界清楚直接出 ≤40 行短 Spec + 垂直切片工单
                     │ planner.py lint 通过       ◀── [第 1 次确认] 启动卡（AC + 工单表）
                     ▼
                   监工 (planner) ◀── planner.py：选单 / 派单 / 复跑 / 审查 / 提交
                     │ 一次派一张工单（纯本地无头阻塞命令 pi -p / grok --prompt-file）
                     ▼
                   执行者 (implement) ──▶ 写代码、跑测试、交卷
                     │
                     ▼
                   监工验货：原样复跑 verify 看退出码 ──▶ 独立干净会话只审 diff + spec
                     ├── 通过 ──▶ planner.py pass（校验 tree 未漂移 + 未改 acceptance/）──▶ commit 下一张
                     ├── 不通过 ──▶ planner.py fail（写打回单，续接原执行者）
                     └── 满 3 轮 / Spec 漏洞 ──▶ 自动 git stash 清场 + 阻塞卡（A/B 方案）  ◀── 你拍板
                     │
                     ▼
                   全部完成 ──▶ planner.py summary（从退出码生成 AC 达成表）  ◀── [第 2 次确认] 看结果
```

---

## 两道硬门禁

### 门禁 A：`templates/acceptance-guard/` —— 让 AI 改不了验收测试

把 [`templates/acceptance-guard/`](templates/acceptance-guard/README.md) 复制到任意目标仓库，实现阶段任何对 `acceptance/` 的 `Edit / Write / MultiEdit` 都会被立即拦截（同时支持 **Claude Code Hook** 与 **Pi Extension**，fail-closed）：

```bash
cp -R <two-touch-repo>/templates/acceptance-guard/.claude <目标仓库>/
cp -R <two-touch-repo>/templates/acceptance-guard/.pi      <目标仓库>/
chmod +x <目标仓库>/.claude/hooks/protect-acceptance.sh
```

> 仅以 `ACCEPTANCE_UNLOCK=1` 启动的隔离测试会话放行写入；收尾前再用 `git diff <冻结sha> -- acceptance/` 兜底防止 shell 命令绕过。

### 门禁 B：`planner.py` —— 零外部依赖的确定性调度器

基于 Python 3.9+ 标准库编写，[`planner.py`](skills/planner/scripts/planner.py) 是 `.scratch/<slug>/manifest.json` 的唯一写入者：

| 子命令 | 它强硬拦住什么 |
|---|---|
| `lint` | 非法状态、悬空或成环依赖、缺 `verify` 命令、有顶层 AC 没被工单覆盖、无全绿记录却标 DONE |
| `next` | 从依赖拓扑自动计算下一张可执行工单，不让模型自己瞎算 |
| `start` | 工作区不干净就拒绝开工；记录 `base_sha` 与既有脏文件指纹，自动渲染带交卷协议的派单 |
| `verify` | 在仓库根原样复跑全部 `verify` 命令，把真实退出码、Git tree 指纹和日志路径写回 manifest |
| `review` | 生成单次干净上下文验货派单；仅纯文档改动允许 `--skip`（脚本按白名单路径校验） |
| `pass` | `verify` 未全绿、验证后工作区又改过、缺当前 tree 的独立审查结论、或改动了冻结 `acceptance/`，一律拒签 |
| `fail` | 递增重试并渲染打回单；第 3 次失败自动置 `BLOCKED` 并 `git stash` 清场（保留既有未提交改动） |
| `block` | 结构性阻塞置位、自动清场并打印标准化 A/B 决策卡模板 |
| `summary` | 进度表与顶层 AC 达成表直接从 `verify` 退出码推演生成，杜绝模型嘴上汇报假 PASS |

<details>
<summary>查看最小 <code>manifest.json</code> 结构与自测命令</summary>

```json
{
  "feature_slug": "demo",
  "status": "TODO",
  "spec": ".scratch/demo/spec.md",
  "acceptance": [{ "text": "导出的文件能被下游读入", "tickets": ["01-export"] }],
  "tickets": [{
    "id": "01-export",
    "file": ".scratch/demo/issues/01-export.md",
    "title": "导出功能",
    "blocked_by": [],
    "status": "TODO",
    "base_sha": null,
    "commit_sha": null,
    "retries": 0,
    "verify": ["python3 -m pytest tests/test_export.py -q"]
  }]
}
```

```bash
# 运行离线单测（临时 Git 仓库内验证，无外部服务依赖）
python3 -m pytest skills/planner/scripts/test_planner.py -q
```

</details>

---

## 30 秒上手

### 方式一：完整套件（推荐：含全局规则 + 7 个核心技能 + `acceptance-guard` 守卫模板）

```bash
git clone https://github.com/LaoBoSL/two-touch.git ~/two-touch
~/two-touch/install.sh
```

[`install.sh`](install.sh) 将唯一全局规则 [`rules/AGENTS.md`](rules/AGENTS.md) 与 [`skills/`](skills) 下的 7 个内置技能软链至 `~/.agents/skills`、Claude Code、Pi 以及本机已安装的 CLI Agent（Devin / Codex / Grok / Qoder CLI / Gemini CLI / ZCode / Copilot）。

### 方式二：通用 `npx skills` CLI（支持 Claude Code / Cursor / Codex / Pi / Gemini 等）

```bash
npx skills add LaoBoSL/two-touch
```

### 方式三：Claude Code 原生插件市场

```text
/plugin install two-touch --marketplace LaoBoSL/two-touch
```

*（如使用较早版本的 Claude Code，可分两步执行：`/plugin marketplace add LaoBoSL/two-touch` 后再 `/plugin install two-touch@two-touch`。）*

**可选环境变量（解耦默认执行/审查模型，按需配置）：**

```bash
export TWO_TOUCH_EXECUTOR_AGENT=pi          # pi 或 grok（默认 pi）
export TWO_TOUCH_EXECUTOR_MODEL=deepseek-chat  # 可选：指定快速非 Opus 模型
export TWO_TOUCH_REVIEWER_AGENT=grok        # pi 或 grok（默认 grok）
export TWO_TOUCH_REVIEWER_MODEL=...         # 可选：指定验货模型
```

**日常怎么喊：**
- 单功能需求：`/feature 帮我加一个订单按状态筛选`
- 跨模块多工单：`/epic 重构认证与权限中间件`
- 切会话留交接：直接对 Agent 说 `交接` / `接手`（或 `handoff` / `resume`）

---

## 我们故意不做什么

- **不依赖外部编排服务或常驻 bot**：所有流转在本机无头命令完成，零守护进程、零网络抖动故障面。
- **不写冗长交接仪式文件**：砍掉了多余的休眠/唤醒状态文件与多级复杂风控，只保留核心门禁。
- **不写八股文 Spec**：拒绝长篇 User Stories 模板，日常意图控制在 5~15 行、Epic Spec 控制在 40 行以内，人一眼就能审完。

---

## 仓库结构

```text
two-touch/
├── .claude-plugin/                # Claude Code 插件与市场清单及图标
├── .github/workflows/ci.yml       # 自动化 CI（pytest、Hook 守卫、安装器幂等校验）
├── README.md                      # 英文主文档
├── README.zh-CN.md                # 简体中文文档
├── WORKFLOW.md                    # 架构蓝图：三层结构、入口、角色与状态落盘契约
├── rules/AGENTS.md                # 全局规则唯一真源（红线、通用工具、Ponytail 编码准则、交接触发）
├── install.sh                     # 一键软链全局规则与核心技能到本机各 Agent
├── templates/acceptance-guard/    # 可复制到任意项目的验收测试物理冻结守卫模板
└── skills/                        # 7 个零外部依赖的核心技能
    ├── feature/                   # 二档主力：短意图 -> 冻结验收 -> 实现 -> 独立审查
    ├── acceptance-tests/          # 隔离写黑盒验收测试
    ├── epic/                      # 三档大脑：短 Spec 与垂直切片拆单
    ├── planner/                   # 三档监工 + 零依赖调度脚本 scripts/planner.py
    ├── implement/                 # 执行者指南（MIT，源自 mattpocock/skills）
    ├── grilling/                  # 需求设计树追问（MIT，源自 mattpocock/skills）
    └── handoff/                   # 仓外交接（写入 .git/handoff.md）
```

## License

[MIT](LICENSE)
