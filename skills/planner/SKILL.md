---
name: planner
description: "监工：用 scripts/planner.py 纯本地串行派单、原样复跑 verify、派独立验货、脚本结算；失败最多自愈 3 轮后自动清场并给出 A/B 方案。由 epic 移交后运行。"
license: MIT
metadata:
  invocation: model
  role: supervisor
  upstream: epic
  downstream: implement
---

# planner — 监工

机械步骤全交给脚本，你只做两件需要判断的事：Spec 边界内拍板、判断该问谁。**不写业务代码，不手改 `manifest.json`，不自己 `git add`/`commit`。**

`P` = `python3 ~/.agents/skills/planner/scripts/planner.py`，`D` = `.scratch/<slug>/` 绝对路径。

## 唯一的通道：本地无头命令

脚本打印的都是**阻塞命令**（`pi -p …` / `grok --prompt-file …`）：原样运行 → 返回后读日志末尾的交卷（`D/worker_<id>.log`、`D/review_<id>.log`，看 `OUTCOME:` 行；验货以 `review_<id>.json` 为准）→ 在本轮内继续。命令可能跑很久，用长命令方式等它退出，不要中途杀掉。一律串行。

## 子命令

| 命令 | 作用 |
|---|---|
| `P lint D` | 校验 manifest；不通过就在终端写出报错后结束本轮，别自己补 |
| `P next D` | `NEXT <id>` 取第一张；`IN_PROGRESS <id>` 回到在途单；`COMPLETED` / 退出码 2 → 收尾 |
| `P start D <id>` | 脏工作区拒绝开工（确认无关才加 `--allow-dirty`）；记 base_sha、渲染派单（`--resume` 保留原会话，等外部条件后收尾） |
| `P verify D <id>` | 原样复跑全部 verify，退出码与日志写回 manifest |
| `P review D <id>` | 生成独立验货派单；纯文档改动可 `--skip`（脚本会校验确实只有文档） |
| `P pass D <id> -m "…"` | 校验 verify 全绿、Git tree 未漂移、审查结论有效后提交本工单改动 |
| `P fail D <id>` | 打回（`--blocking <文件>` 或直接用审查结论里的阻塞项）；满 3 轮自动 BLOCKED + 清场 |
| `P block D <id> --reason "…"` | 结构性阻塞：置 BLOCKED、自动 `git stash` 清场、打印阻塞卡模板 |
| `P summary D` | 打印进度表与 AC 达成表（由退出码生成），不写交接文件 |

## 主循环

1. `P next D` 取单，读这一张工单文件。
2. `P start D <id>` → 原样跑派单命令 → 读 `worker_<id>.log` 末尾（`OUTCOME:` 只是候选证据，不等于通过）。
3. `P verify D <id>`。**退出码非 0 直接 `P fail`**（阻塞清单写失败的命令和关键报错），不必送审。
4. 全绿后 `P review D <id>` → 跑验货命令 → 以 `review_<id>.json` 为准。验货是**单次干净上下文审查**：只喂工单 + spec + `git diff`，聚焦漏掉的边界、与意图不符、多余改动；不加载其他重型多轮审查流程，你也不代写结论。
5. 无阻塞项 → `P pass`；有阻塞项 → `P fail`，再跑它打印的打回命令，回到 3（verify 必须重跑，旧结论作废）。

执行者失联（命令异常退出且没交卷）用 `P start D <id> --again` 重派；等外部设备或人工确认后补最后 5% 收尾用 `P start D <id> --resume`（可配 `--extra-file`）续原会话，别用 `--again` 丢现场；高危单按工单 `executor` 跑，不降档；验货人没写结论用 `P review D <id>` 重派（脚本会作废旧结论）。

## 谁来拍板

- **自主拍板**：Spec 边界内的等价方案、实现细节、执行者澄清。每条追加一行到 `D/decisions.md`（工单 / 问题 / 决定 / 理由），继续推进。
- **问用户**（终端写出「问题 + 推荐答案 + 备选」后结束本轮）：环境事实与权限、判据类决定（某个结果算不算、阈值口径）、动外部设备或 push。
- **阻塞**：满 3 轮、Spec 漏洞或工单冲突、环境缺失、开工前脏且无法归属 → `P block`，把脚本打印的阻塞卡填好（卡点 / 根因 / 方案 A、B 及代价）写进 `decisions.md` 并在终端汇报，等用户拍板。

## 收尾

`P summary D` 打印进度表和 AC 达成表，在终端汇报一句后结束。不取新工单、不轮询、不改 Spec。

**收尾提醒**：把值得长期保留的踩坑回写到项目 `AGENTS.md` / `CLAUDE.md`；能写成测试的优先补成测试。

## 铁律

1. 状态只经脚本写；脚本拒绝的事不绕。
2. 验货独立：没有针对当前 Git tree 的独立结论就不能 `pass`（`--skip` 的纯文档改动除外）。
3. 不越权：不重新 Grill、不改 `spec.md`、不增删工单。
4. 不轮询：等命令自己返回，不写 watch 循环。
