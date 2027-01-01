"""planner.py 自测：python3 -m pytest test_planner.py -q（临时 git 仓库，纯本地无头命令）。"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PLANNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "planner.py")


def sh(cmd, cwd):
    subprocess.run(cmd, shell=True, cwd=cwd, check=True, capture_output=True)


def run(*args, cwd=None, env=None):
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run([sys.executable, PLANNER] + list(args), cwd=cwd, env=merged_env, capture_output=True, text=True)


def read(d):
    return json.load(open(os.path.join(d, "manifest.json")))


def write(d, m):
    json.dump(m, open(os.path.join(d, "manifest.json"), "w"), ensure_ascii=False)


def ticket(tid, blocked_by=(), verify=("test -f out.txt",)):
    return {"id": tid, "file": ".scratch/feat/issues/%s.md" % tid, "title": "标题 " + tid, "blocked_by": list(blocked_by),
            "status": "TODO", "base_sha": None, "commit_sha": None, "retries": 0, "verify": list(verify)}


def manifest(**over):
    m = {"feature_slug": "feat", "status": "TODO", "spec": ".scratch/feat/spec.md", "updated_at": "",
         "tickets": [ticket("01-a"), ticket("02-b", ["01-a"])],
         "acceptance": [{"text": "能产出 out.txt", "tickets": ["01-a", "02-b"]}]}
    m.update(over)
    return m


@pytest.fixture
def repo(tmp_path):
    root = str(tmp_path)
    sh("git init -q && git config user.email t@t && git config user.name t", root)
    d = os.path.join(root, ".scratch", "feat")
    os.makedirs(os.path.join(d, "issues"))
    for name in ("spec.md", "issues/01-a.md", "issues/02-b.md"):
        open(os.path.join(d, name), "w").write("x\n")
    write(d, manifest())
    sh("git add -A && git commit -qm init", root)
    return root, d


def write_review_result(d, tid="01-a", blocking=(), review_id=None):
    if review_id is None:
        review_id = next(t["review"]["review_id"] for t in read(d)["tickets"] if t["id"] == tid)
    (Path(d) / ("review_%s.json" % tid)).write_text(json.dumps({"review_id": review_id, "blocking": list(blocking)}))


def review_clean(d, tid="01-a", blocking=()):
    assert run("review", d, tid).returncode == 0
    write_review_result(d, tid, blocking)


def test_lint_ok_and_frontier(repo):
    _, d = repo
    r = run("lint", d)
    assert r.returncode == 0 and "2 张工单，1 张可立即开工" in r.stdout
    r = run("next", d)
    assert "NEXT 01-a" in r.stdout and "NEXT 02-b" not in r.stdout


def test_dependency_diagnostics_preserve_order(repo):
    _, d = repo
    m = manifest(tickets=[ticket("02-b", ["01-a"]), ticket("01-a", ["01-a"])])
    write(d, m)
    result = run("next", d)
    assert result.returncode == 3
    assert result.stderr.splitlines()[1:] == ["- 依赖成环：02-b, 01-a"]

    m["tickets"].append(ticket("01-a", ["missing"]))
    write(d, m)
    result = run("next", d)
    assert result.returncode == 3
    assert result.stderr.splitlines()[1:] == [
        "- 工单 id 重复：'01-a'", "- 01-a: blocked_by 悬空引用 'missing'",
    ]


@pytest.mark.parametrize("mutate,expect", [
    (lambda m: m.update(status="DONE"), "顶层 status"),
    (lambda m: m["tickets"][0].update(status="CANCELLED"), "01-a: status"),
    (lambda m: m["tickets"][1].update(blocked_by=["09-x"]), "悬空引用"),
    (lambda m: m["tickets"][0].update(blocked_by=["02-b"]), "依赖成环"),
    (lambda m: m["tickets"][0].pop("verify"), "verify 必须是非空"),
    (lambda m: m["tickets"][0].update(review_tier="L1"), "未知字段 review_tier"),
    (lambda m: m["tickets"][0].update(status="DONE"), "没有全绿的 verified"),
    (lambda m: m.update(acceptance=[{"text": "没人管", "tickets": []}]), "Spec 缺口"),
    (lambda m: m.pop("acceptance"), "acceptance 必须是非空数组"),
    (lambda m: m["tickets"].pop(), "issues/02-b.md 没有对应"),
    (lambda m: m.update(transport="local"), "顶层未知字段 transport"),
    (lambda m: m.update(acceptance_frozen_ref="not-a-commit"), "不是合法的 commit id"),
    (lambda m: m.update(acceptance_frozen_ref="HEAD"), "不是合法的 commit id"),
    (lambda m: m.update(acceptance_frozen_ref="deadbeef"), "不是合法的 commit id"),
])
def test_lint_rejects(repo, mutate, expect):
    _, d = repo
    m = manifest()
    mutate(m)
    write(d, m)
    r = run("lint", d)
    assert r.returncode == 3 and expect in r.stderr


def test_happy_path_commits_only_ticket_changes(repo):
    root, d = repo
    open(os.path.join(root, "mine.txt"), "w").write("用户自己没提交的改动\n")
    r = run("start", d, "01-a")
    assert r.returncode == 1 and "mine.txt" in r.stderr  # 脏工作区不开工
    r = run("start", d, "02-b", "--allow-dirty")
    assert r.returncode == 1 and "不在 Frontier" in r.stderr
    sh("git add mine.txt", root)
    r = run("start", d, "01-a", "--allow-dirty")
    assert r.returncode == 0 and "pi -p --session-id" in r.stdout and "dispatch_01-a.md" in r.stdout
    brief = open(os.path.join(d, "dispatch_01-a.md")).read()
    assert "交卷协议" in brief and "`test -f out.txt`" in brief
    assert read(d)["tickets"][0]["dispatch_id"]

    r = run("start", d, "01-a", "--again")
    assert r.returncode == 0 and "dispatch_01-a.md" in r.stdout
    assert run("verify", d, "01-a").returncode == 1  # 执行者还没干活
    assert run("pass", d, "01-a", "-m", "x").returncode == 1
    (Path(root) / "out.txt").write_text("1\n")
    assert run("verify", d, "01-a").returncode == 0
    assert run("pass", d, "01-a", "-m", "x").returncode == 1 and "独立审查" in run("pass", d, "01-a", "-m", "x").stderr
    (Path(root) / "out.txt").write_text("verify 之后又改\n")
    r = run("review", d, "01-a")
    assert r.returncode == 1 and "工作区又变了" in r.stderr
    assert run("verify", d, "01-a").returncode == 0
    review_clean(d)
    r = run("pass", d, "01-a", "-m", "产出 out.txt")
    assert r.returncode == 0, r.stderr
    t = read(d)["tickets"][0]
    assert t["status"] == "DONE" and t["commit_sha"]
    files = subprocess.run("git show --name-only --format=%s HEAD", shell=True, cwd=root, capture_output=True, text=True).stdout
    assert "01-a: 产出 out.txt" in files and "out.txt" in files and "mine.txt" not in files and ".scratch/" not in files
    assert "mine.txt" in subprocess.run("git status --porcelain", shell=True, cwd=root, capture_output=True, text=True).stdout

    r = run("summary", d)
    assert r.returncode == 1 and "还有未完成的工单" in r.stderr
    assert "NEXT 02-b" in run("next", d).stdout


def test_touching_preexisting_dirty_file_blocks_pass(repo):
    root, d = repo
    (Path(root) / "mine.txt").write_text("a\n")
    assert run("start", d, "01-a", "--allow-dirty").returncode == 0
    (Path(root) / "out.txt").write_text("1\n")
    (Path(root) / "mine.txt").write_text("执行者也改了\n")
    assert run("verify", d, "01-a").returncode == 0
    review_clean(d)
    r = run("pass", d, "01-a", "-m", "x")
    assert r.returncode == 1 and "无法归属" in r.stderr


def test_review_result_must_match_current_review(repo):
    root, d = repo
    assert run("start", d, "01-a").returncode == 0
    (Path(root) / "out.txt").write_text("1\n")
    assert run("verify", d, "01-a").returncode == 0
    review_clean(d)
    stale = next(t["review"]["review_id"] for t in read(d)["tickets"] if t["id"] == "01-a")
    write_review_result(d, review_id="stale-id")
    assert run("pass", d, "01-a", "-m", "x").returncode == 1  # 结论 review_id 不匹配当前审查，作废
    write_review_result(d)
    assert run("pass", d, "01-a", "-m", "x").returncode == 0
    assert stale in open(os.path.join(d, "review_01-a.json")).read()


def test_review_skip_only_for_docs(repo):
    root, d = repo
    m = read(d)
    for t in m["tickets"]:
        t["verify"] = ["true"]
    write(d, m)
    assert run("start", d, "01-a").returncode == 0
    (Path(root) / "README.md").write_text("docs\n")
    assert run("verify", d, "01-a").returncode == 0
    r = run("review", d, "01-a", "--skip")
    assert r.returncode == 0 and "免审" in r.stdout
    assert run("pass", d, "01-a", "-m", "docs").returncode == 0

    assert run("start", d, "02-b").returncode == 0
    (Path(root) / "core.py").write_text("x = 1\n")
    assert run("verify", d, "02-b").returncode == 0
    r = run("review", d, "02-b", "--skip")
    assert r.returncode == 1 and "core.py" in r.stderr


def test_review_brief_is_single_clean_context_review(repo):
    root, d = repo
    assert run("start", d, "01-a").returncode == 0
    (Path(root) / "out.txt").write_text("1\n")
    assert run("verify", d, "01-a").returncode == 0
    assert run("review", d, "01-a").returncode == 0
    brief = (Path(d) / "review_01-a.md").read_text()
    assert "单次" in brief and "漏掉的边界" in brief and "多余的改动" in brief
    assert "不加载其它审查流程" in brief and "grill" not in brief.lower()
    dispatch_text = (Path(d) / "dispatch_01-a.md").read_text()
    assert "加载 skill `implement`" in dispatch_text and "grill" not in dispatch_text.lower()


def test_fail_uses_review_result_then_blocks_after_three_rounds(repo):
    root, d = repo
    assert run("start", d, "01-a").returncode == 0
    (Path(root) / "out.txt").write_text("1\n")
    assert run("verify", d, "01-a").returncode == 0
    item = {"problem": "边界值没处理", "where": "out.txt:1", "repro": "test -s out.txt", "expected": "文件非空"}
    review_clean(d, blocking=[item])
    r = run("fail", d, "01-a")
    assert r.returncode == 0 and "retries=1" in r.stdout and "--session-id" in r.stdout
    rework = open(os.path.join(d, "rework_01-a.md")).read()
    assert all(v in rework for v in item.values()) and "交卷协议" in rework
    assert read(d)["tickets"][0]["review"] is None  # 旧结论作废，必须重新送审

    for n in (2, 3):
        r = run("fail", d, "01-a", "--blocking", os.path.join(d, "rework_01-a.md"))
        assert "retries=%d" % n in r.stdout or "BLOCKED" in r.stdout
    m = read(d)
    assert m["status"] == "BLOCKED" and m["tickets"][0]["retries"] == 3
    assert run("next", d).returncode == 2
    r = run("summary", d)
    assert r.returncode == 0 and "BLOCKED" in r.stdout and "卡点：01-a" in r.stdout and "踩坑回写" in r.stdout


def test_block_stashes_ticket_changes_and_keeps_manifest(repo):
    root, d = repo
    assert run("start", d, "01-a").returncode == 0
    (Path(root) / "out.txt").write_text("1\n")
    r = run("block", d, "01-a", "--reason", "环境缺依赖")
    assert r.returncode == 0 and "环境缺依赖" in r.stdout and "方案 A" in r.stdout
    assert not (Path(root) / "out.txt").exists()  # 已自动清场
    assert read(d)["tickets"][0]["status"] == "BLOCKED"
    assert subprocess.run("git stash list", shell=True, cwd=root, capture_output=True, text=True).stdout.strip()


def test_block_preserves_preexisting_dirty(repo):
    root, d = repo
    (Path(root) / "user.txt").write_text("keep me\n")
    assert run("start", d, "01-a", "--allow-dirty").returncode == 0
    (Path(root) / "out.txt").write_text("1\n")
    r = run("block", d, "01-a", "--reason", "阻塞测试")
    assert r.returncode == 0
    assert not (Path(root) / "out.txt").exists()
    assert (Path(root) / "user.txt").read_text() == "keep me\n"


def test_frozen_acceptance_cannot_be_changed_by_a_ticket(repo):
    root, d = repo
    acc = Path(root) / "acceptance"
    acc.mkdir()
    (acc / "test_x.py").write_text("def test_x():\n    assert True\n")
    sh("git add -A && git commit -qm freeze", root)
    m = read(d)
    m["acceptance_frozen_ref"] = subprocess.check_output(["git", "rev-parse", "--short=8", "HEAD"], cwd=root, text=True).strip()
    write(d, m)
    assert run("lint", d).returncode == 0
    assert run("start", d, "01-a").returncode == 0
    (Path(root) / "out.txt").write_text("1\n")
    (acc / "test_x.py").write_text("def test_x():\n    assert False\n")
    assert run("verify", d, "01-a").returncode == 0
    review_clean(d)
    r = run("pass", d, "01-a", "-m", "x")
    assert r.returncode == 1 and "acceptance/" in r.stderr and "test_x.py" in r.stderr
    assert read(d)["tickets"][0]["status"] == "IN_PROGRESS"

    sh("git checkout -- acceptance", root)
    assert run("verify", d, "01-a").returncode == 0
    review_clean(d)
    assert run("pass", d, "01-a", "-m", "x").returncode == 0


def test_completed_summary(repo):
    root, d = repo
    for tid in ("01-a", "02-b"):
        assert run("start", d, tid).returncode == 0
        open(os.path.join(root, "out.txt"), "a").write(tid)
        assert run("verify", d, tid).returncode == 0
        review_clean(d, tid)
        assert run("pass", d, tid, "-m", "x").returncode == 0
    assert "COMPLETED" in run("next", d).stdout
    r = run("summary", d)
    assert r.returncode == 0 and "COMPLETED" in r.stdout and "✅ 能产出 out.txt" in r.stdout
    assert read(d)["status"] == "COMPLETED" and run("lint", d).returncode == 0
    assert not (Path(d) / "handoff_to_brain.md").exists()  # 不再生成交接仪式文件


def test_ticket_executor_override_and_lint(repo):
    root, d = repo
    for bad in ("pi", {"agent": "pi", "extra": 1}, {"agent": "claude"}, {"model": "  "}):
        m = manifest()
        m["tickets"][0]["executor"] = bad
        write(d, m)
        r = run("lint", d)
        assert r.returncode == 3 and "executor" in r.stderr

    m = manifest()
    m["tickets"][1]["executor"] = {"agent": "pi", "model": "deepseek-chat"}
    write(d, m)
    assert run("lint", d).returncode == 0

    r = run("start", d, "01-a", env={"TWO_TOUCH_EXECUTOR_MODEL": ""})
    assert r.returncode == 0 and "pi -p --session-id" in r.stdout and "--model" not in r.stdout
    (Path(root) / "out.txt").write_text("1\n")
    assert run("verify", d, "01-a").returncode == 0
    review_clean(d, "01-a")
    assert run("pass", d, "01-a", "-m", "done").returncode == 0

    r = run("start", d, "02-b")
    assert r.returncode == 0 and "--model deepseek-chat" in r.stdout
    assert run("fail", d, "02-b", "--blocking", os.path.join(d, "spec.md")).returncode == 0
    r = run("fail", d, "02-b", "--blocking", os.path.join(d, "spec.md"))
    assert r.returncode == 0 and "--model deepseek-chat" in r.stdout

    # 仅改 model（省略 agent）也应合法；切到 grok 不带 model 时不应继承 pi 的 model
    m = read(d)
    m["tickets"][1]["executor"] = {"model": "deepseek-chat"}
    write(d, m)
    assert run("lint", d).returncode == 0
    m["tickets"][1]["executor"] = {"agent": "grok"}
    write(d, m)
    assert run("lint", d).returncode == 0
    r = run("start", d, "02-b", "--again", env={"TWO_TOUCH_EXECUTOR_MODEL": ""})
    assert r.returncode == 0 and "grok --prompt-file" in r.stdout and "deepseek-chat" not in r.stdout and " -m " not in r.stdout


def test_env_executor_and_reviewer_model_override(repo):
    root, d = repo
    env = {
        "TWO_TOUCH_EXECUTOR_AGENT": "pi",
        "TWO_TOUCH_EXECUTOR_MODEL": "fast-non-opus",
        "TWO_TOUCH_REVIEWER_AGENT": "grok",
        "TWO_TOUCH_REVIEWER_MODEL": "reviewer-fast",
    }
    r = run("start", d, "01-a", env=env)
    assert r.returncode == 0 and "--model fast-non-opus" in r.stdout
    (Path(root) / "out.txt").write_text("1\n")
    assert run("verify", d, "01-a", env=env).returncode == 0
    r = run("review", d, "01-a", env=env)
    assert r.returncode == 0 and "grok --prompt-file" in r.stdout and "-m reviewer-fast" in r.stdout


def test_start_injects_upstream_commits_and_decisions(repo):
    root, d = repo
    assert run("start", d, "01-a").returncode == 0
    assert "## 上游上下文" not in (Path(d) / "dispatch_01-a.md").read_text()
    (Path(root) / "out.txt").write_text("1\n")
    assert run("verify", d, "01-a").returncode == 0
    review_clean(d, "01-a")
    assert run("pass", d, "01-a", "-m", "first").returncode == 0
    sha = read(d)["tickets"][0]["commit_sha"]
    decisions = Path(d) / "decisions.md"
    decisions.write_text("01-a | 策略 | 用默认值 | 兼容\n")

    assert run("start", d, "02-b").returncode == 0
    brief = (Path(d) / "dispatch_02-b.md").read_text()
    assert "## 上游上下文" in brief and sha[:8] in brief and str(decisions) in brief


def test_start_resume_reuses_dispatch_id(repo):
    root, d = repo
    assert run("start", d, "01-a").returncode == 0
    sid1 = read(d)["tickets"][0]["dispatch_id"]
    assert sid1

    assert run("start", d, "01-a", "--again", "--resume").returncode != 0
    assert run("start", d, "02-b", "--resume").returncode != 0

    extra = Path(d) / "extra.md"
    extra.write_text("外部条件已就绪，请完成最后验证并交卷。")
    r = run("start", d, "01-a", "--resume", "--extra-file", str(extra))
    assert r.returncode == 0
    assert read(d)["tickets"][0]["dispatch_id"] == sid1
    assert f"--session-id {sid1}" in r.stdout and "resume_01-a.md" in r.stdout
    resume_md = (Path(d) / "resume_01-a.md").read_text()
    assert "外部条件已就绪" in resume_md and "交卷协议" in resume_md
