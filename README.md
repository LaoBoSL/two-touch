<div align="center">

# two-touch

**A local-first AI coding workflow that budgets human attention to at most two touches — freeze black-box tests first, let deterministic scripts gate the rest.**

English | [简体中文](README.zh-CN.md)

[![CI](https://github.com/LaoBoSL/two-touch/actions/workflows/ci.yml/badge.svg)](https://github.com/LaoBoSL/two-touch/actions/workflows/ci.yml)
![3-Tier Routing](https://img.shields.io/badge/routing-3_tiers-111827?style=flat-square)
![Frozen Acceptance](https://img.shields.io/badge/acceptance-hook_%2B_git_locked-dc2626?style=flat-square)
![Pure Local](https://img.shields.io/badge/runtime-pure_local-0f766e?style=flat-square)
![Stdlib Only](https://img.shields.io/badge/planner.py-Python_3.9%2B_stdlib-2563eb?style=flat-square)
![MIT License](https://img.shields.io/badge/license-MIT-64748b?style=flat-square)

[Design Principles](#design-principles) · [3-Tier Routing](#3-tier-routing) · [End-to-End Pipelines](#end-to-end-pipelines) · [Two Hard Gates](#two-hard-gates) · [30-Second Quickstart](#30-second-quickstart) · [What We Don't Do](#what-we-intentionally-dont-do)

</div>

---

Most AI coding workflows die from two things: **draining human attention on endless approval popups and terminal switching**, and **letting the agent silently edit tests to make CI green**.

`two-touch` compresses the entire loop into local plain text and deterministic scripts. Humans only decide three things — **what to build, what "done" looks like, and which fork to take when blocked**. Everything else — writing black-box tests, implementing features, re-running verification, independent diff review, stashing failures, and committing — runs through agents constrained by hard script gates.

## Design Principles

1. **Human attention on a strict budget**: A standard feature touches you **at most twice** (1. approve short intent + frozen tests → 2. review final result). No multi-round plan rituals or unsolicited progress chatter.
2. **Physically frozen acceptance tests**: An isolated session *that cannot see implementation reasoning* writes black-box tests into `acceptance/` first. During implementation, both tool hooks and `git diff` block any modification to `acceptance/`.
3. **Scripts verify; models don't self-certify**: Queue state, command exit codes, git tree drift checks, and 3-round circuit-breaking with `git stash` cleanup are enforced by zero-dependency [`planner.py`](skills/planner/scripts/planner.py). **An agent's prose claim is never accepted as proof.**

---

## 3-Tier Routing

> Don't shoot a mosquito with a cannon. Match the workflow overhead to the size of the change.

| Tier | When to use | Entry point | Human touches | Core safeguard |
|---|---|---|---|---|
| **Tier 1 · Direct** | Clear one-liner, 1–2 files | Ask directly (no command) | **1** (review result) | Global coding standard (`Ponytail`) minimal edits |
| **Tier 2 · `/feature`** | **Single feature / medium change (~80% of daily work)** | `/feature <request>` | **2** | 5–15 line intent + isolated frozen `acceptance/` + clean-context review + lessons learned |
| **Tier 3 · `/epic`** | Cross-module task with ≥3 dependent tickets | `/epic <request>` | **2** (plus blockers only) | ≤40 line Spec + `planner.py` serial hard gates + 3-strike auto-stash circuit breaker |

---

## End-to-End Pipelines

### Tier 2 · `/feature` (Daily Workhorse)

```text
  Your request ──▶ 1. Write short intent (specs/<date>-<slug>.md, 5–15 lines)
                         │
                         ▼  Main session spawns an isolated session (ACCEPTANCE_UNLOCK=1, zero shared reasoning)
                   2. Write black-box tests in acceptance/ & confirm expected red failures
                         │
                         ▼  ◀── [Touch #1] Glance at intent + test mapping, commit acceptance/ to freeze
                   3. Implement uninterrupted (Hooks block any write to acceptance/)
                         │
                         ▼
                   4. Anti-bypass check (git diff <freeze-sha> -- acceptance/ must be empty)
                      + Clean-context diff review (no Opus)
                      + Append 3–5 line implementation log & write recurring gotchas to AGENTS.md
                         │
                         ▼  ◀── [Touch #2] Receive final report
```

### Tier 3 · `/epic` + `planner` (Multi-Ticket Hard-Gated Pipeline)

```text
  Large request ──▶ Brain (/epic)
                        │ Grill only if ambiguous; otherwise write ≤40-line Spec + vertical-slice tickets
                        │ planner.py lint passes      ◀── [Touch #1] Kickoff card (AC + ticket table)
                        ▼
                    Supervisor (planner) ◀── planner.py: next / start / verify / review / pass
                        │ Dispatches one ticket at a time via local headless CLI (pi -p / grok --prompt-file)
                        ▼
                    Executor (implement) ──▶ Write code, run tests, report OUTCOME
                        │
                        ▼
                    Supervisor verification: re-run verify verbatim ──▶ Clean-context reviewer (diff + spec only)
                        ├── Clean ──▶ planner.py pass (checks tree drift + frozen acceptance/) ──▶ commit & next
                        ├── Issues ──▶ planner.py fail (write rework brief, resume same executor session)
                        └── 3 strikes / Spec flaw ──▶ auto git stash cleanup + Blocker Card (A/B)  ◀── You decide
                        │
                        ▼
                    All done ──▶ planner.py summary (AC matrix derived from exit codes)  ◀── [Touch #2] Final report
```

---

## Two Hard Gates

### Gate A: `templates/acceptance-guard/` — Prevent Agents from Editing Tests

Copy [`templates/acceptance-guard/`](templates/acceptance-guard/README.md) into any target repo. During implementation, any `Edit / Write / MultiEdit` targeting `acceptance/` is denied fail-closed (supports both **Claude Code PreToolUse Hook** and **Pi Extension**):

```bash
cp -R <two-touch-repo>/templates/acceptance-guard/.claude <target-repo>/
cp -R <two-touch-repo>/templates/acceptance-guard/.pi      <target-repo>/
chmod +x <target-repo>/.claude/hooks/protect-acceptance.sh
```

> Only sessions launched with `ACCEPTANCE_UNLOCK=1` may write to `acceptance/`. Before wrapping up, `git diff <freeze-sha> -- acceptance/` serves as the final defense against shell workarounds.

### Gate B: `planner.py` — Zero-Dependency Deterministic Orchestrator

Written purely in Python 3.9+ standard library, [`planner.py`](skills/planner/scripts/planner.py) is the sole mutator of `.scratch/<slug>/manifest.json`:

| Subcommand | What it strictly enforces |
|---|---|
| `lint` | Rejects invalid states, dangling/cyclic dependencies, missing `verify` commands, uncovered top-level ACs, or `DONE` without passing verification |
| `next` | Computes the next ready ticket from dependency topology instead of letting an LLM guess |
| `start` | Refuses to start on a dirty working tree (unless `--allow-dirty`); records `base_sha` & preexisting dirty file hashes, renders dispatch prompt |
| `verify` | Re-runs every `verify` command verbatim at repo root; records exit codes, git tree hash, and logs into manifest |
| `review` | Generates an isolated clean-context review brief; `--skip` is restricted to doc-only paths validated by regex |
| `pass` | Refuses to commit if `verify` isn't green, tree drifted after `verify`, clean review JSON is missing/stale, or frozen `acceptance/` was touched |
| `fail` | Increments retry counter and renders rework prompt; on the 3rd failure, marks `BLOCKED` and runs `git stash` cleanup (preserving preexisting dirty files) |
| `block` | Marks structural blocker, auto-stashes ticket changes, and prints a standardized A/B decision card |
| `summary` | Derives the progress table and top-level AC matrix strictly from `verify` exit codes — never from model self-reports |

<details>
<summary>Minimal <code>manifest.json</code> example &amp; offline test suite</summary>

```json
{
  "feature_slug": "demo",
  "status": "TODO",
  "spec": ".scratch/demo/spec.md",
  "acceptance": [{ "text": "Exported file can be parsed downstream", "tickets": ["01-export"] }],
  "tickets": [{
    "id": "01-export",
    "file": ".scratch/demo/issues/01-export.md",
    "title": "Add export command",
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
# Run the offline test suite (uses temporary git repos, zero external services)
python3 -m pytest skills/planner/scripts/test_planner.py -q
```

</details>

---

## 30-Second Quickstart

### Option 1 — Full Suite (Recommended: global rules + 7 skills + `acceptance-guard` template)

```bash
git clone https://github.com/LaoBoSL/two-touch.git ~/two-touch
~/two-touch/install.sh
```

[`install.sh`](install.sh) links [`rules/AGENTS.md`](rules/AGENTS.md) and the 7 built-in skills under [`skills/`](skills) to `~/.agents/skills`, Claude Code, Pi, and any installed local CLI agents (Devin, Codex, Grok, Qoder CLI, Gemini CLI, ZCode, Copilot). Existing regular rule files are automatically backed up as `*.bak-<timestamp>`.

### Option 2 — Universal `npx skills` CLI (Claude Code, Cursor, Codex, Pi, Gemini, etc.)

```bash
npx skills add LaoBoSL/two-touch
```

### Option 3 — Claude Code Plugin Marketplace

```text
/plugin install two-touch --marketplace LaoBoSL/two-touch
```

*(On older Claude Code builds, register the marketplace first: `/plugin marketplace add LaoBoSL/two-touch` then `/plugin install two-touch@two-touch`.)*

**Optional model overrides** (so you never hardcode provider gateways into skills):

```bash
export TWO_TOUCH_EXECUTOR_AGENT=pi          # pi or grok (default: pi)
export TWO_TOUCH_EXECUTOR_MODEL=deepseek-chat  # optional fast non-Opus model
export TWO_TOUCH_REVIEWER_AGENT=grok        # pi or grok (default: grok)
export TWO_TOUCH_REVIEWER_MODEL=...         # optional reviewer model
```

**Daily invocations:**
- Single feature: `/feature Add status filtering to the orders list`
- Multi-ticket epic: `/epic Refactor authentication and permission middleware`
- Session handoff: say `handoff` / `resume` (or `交接` / `接手`)

---

## What We Intentionally Don't Do

- **No external orchestrator daemons or bots**: Everything runs via local headless CLI invocations. Zero background servers, zero network flakiness.
- **No bloated handoff ceremony files**: No multi-tier risk matrices or sleep/wake state files — only deterministic git-backed gates.
- **No boilerplate PRDs**: No multi-page User Stories or Given-When-Then essays. Daily intents stay 5–15 lines; Epic specs stay under 40 lines.

---

## Repository Layout

```text
two-touch/
├── .claude-plugin/                # Claude Code plugin & marketplace manifests + icon
├── .github/workflows/ci.yml       # Automated pytest, hook, and installer CI
├── README.md                      # English documentation (main)
├── README.zh-CN.md                # 简体中文文档
├── WORKFLOW.md                    # Architecture blueprint: 3 layers, entry points, roles, state layout
├── rules/AGENTS.md                # Single source of truth for global rules & Ponytail coding guidelines
├── install.sh                     # Idempotent symlink installer for rules & core skills
├── templates/acceptance-guard/    # Drop-in Claude Code Hook & Pi Extension to freeze acceptance/
└── skills/                        # 7 self-contained core skills
    ├── feature/                   # Tier 2: short intent -> frozen acceptance -> implement -> review
    ├── acceptance-tests/          # Isolated black-box acceptance test author
    ├── epic/                      # Tier 3 brain: spec & vertical-slice ticket decomposition
    ├── planner/                   # Tier 3 supervisor + zero-dependency scripts/planner.py
    ├── implement/                 # Ticket executor guidelines (MIT, adapted from mattpocock/skills)
    ├── grilling/                  # Design-tree clarification (MIT, adapted from mattpocock/skills)
    └── handoff/                   # Out-of-workspace session handoff (.git/handoff.md)
```

## License

[MIT](LICENSE)
