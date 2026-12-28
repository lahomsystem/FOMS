"""Subprocess tests for `.claude/hooks/post_push_watch.py` (push → CI-GATE 주입).

훅을 실제 프로세스로 실행하고 stdin JSON → stdout JSON(additionalContext) 계약을
검증한다. push 아닌 명령은 무출력, 깨진 stdin 은 fail-open(exit 0).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK = ".claude/hooks/post_push_watch.py"


def _run(payload_text: str) -> subprocess.CompletedProcess:
    """훅을 subprocess 로 실행하고 CompletedProcess 를 반환한다."""
    return subprocess.run(
        [sys.executable, HOOK],
        input=payload_text,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )


def _run_payload(payload: dict) -> subprocess.CompletedProcess:
    return _run(json.dumps(payload))


def test_git_push_deploy_injects_ci_gate() -> None:
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "git push origin deploy"},
            "tool_response": {"stdout": "", "stderr": "To github.com\n   abc..def  deploy -> deploy"},
        }
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout.strip())
    ctx = data["hookSpecificOutput"]["additionalContext"]
    assert data["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert "[CI-GATE]" in ctx
    assert "deploy" in ctx
    assert "tools/harness/ci_watch.py" in ctx


def test_gh_pr_merge_targets_production() -> None:
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "gh pr merge 42 --merge"},
            "tool_response": {"stdout": "Merged pull request #42"},
        }
    )
    assert proc.returncode == 0, proc.stderr
    ctx = json.loads(proc.stdout.strip())["hookSpecificOutput"]["additionalContext"]
    assert "production" in ctx
    # production 은 push CI 가 없다 — 배포 대조 도구로 안내(2026-11-02 설계서 F3)
    assert "check_deploy_drift.py --target production" in ctx and "HEAD production" not in ctx


def test_non_push_command_emits_nothing() -> None:
    proc = _run_payload(
        {"tool_name": "Bash", "tool_input": {"command": "git status"}, "tool_response": {"stdout": ""}}
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == ""


def test_failed_push_is_not_gated() -> None:
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "git push origin deploy"},
            "tool_response": {
                "stderr": "! [rejected]        deploy -> deploy (fetch first)\nfailed to push some refs"
            },
        }
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == ""


def test_broken_stdin_is_fail_open() -> None:
    proc = _run("{ this is not valid json ")
    assert proc.returncode == 0
    assert proc.stdout.strip() == ""


def test_push_with_string_response_is_gated() -> None:
    """tool_response 가 문자열(성공 출력)이어도 push 를 감지한다."""
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "git push"},
            "tool_response": "Everything up-to-date",
        }
    )
    assert proc.returncode == 0, proc.stderr
    ctx = json.loads(proc.stdout.strip())["hookSpecificOutput"]["additionalContext"]
    assert "[CI-GATE]" in ctx


def test_git_push_production_injects_production() -> None:
    """진짜 production push 성공은 production 라우팅으로 게이트를 주입한다."""
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "git push origin production"},
            "tool_response": {"stdout": "", "stderr": "To github.com\n   a..b  production -> production"},
        }
    )
    assert proc.returncode == 0, proc.stderr
    ctx = json.loads(proc.stdout.strip())["hookSpecificOutput"]["additionalContext"]
    assert "production" in ctx
    assert "check_deploy_drift.py --target production" in ctx


def _gate_text(command: str, pushed: str) -> str:
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": command},
            "tool_response": {"stdout": "", "stderr": f"To github.com\n   a..b  {pushed}"},
        }
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip())["hookSpecificOutput"]["additionalContext"]


def test_work_branch_push_says_its_name_and_that_no_ci_runs() -> None:
    """2026-12-01: 작업 가지로 푸시할 때마다 "push 감지 (deploy)" 라며 없는 CI 와 Railway 배포를 확인하라고 했다.
    FOMS CI 는 deploy · main 푸시와 PR 에서만 돈다 — 작업 가지 푸시의 검사 실행은 0건이었다."""
    ctx = _gate_text("git push -u origin harness-cleanup-1130", "harness-cleanup-1130 -> harness-cleanup-1130")
    assert "push 감지 (harness-cleanup-1130)" in ctx and "push 감지 (deploy)" not in ctx
    assert "CI 가 돌지 않는다" in ctx and "check_deploy_drift" not in ctx
    assert "ci_watch.py HEAD harness-cleanup-1130 --quick" in ctx  # PR 이 있으면 그 CI 를 본다
    # 다른 이름으로 올려도 목적지 가지를 말한다
    assert "push 감지 (ci-speed-1201)" in _gate_text("git push origin HEAD:ci-speed-1201", "HEAD -> ci-speed-1201")


def test_임시_브랜치_푸시는_검사가_돌고_배포는_없다고_알린다() -> None:
    """deploy-check/ 는 deploy · main 이 아니어도 GitHub 검사 셋이 돈다(tools/harness/github_first.py)."""
    name = "deploy-check/1224-1030-aaaaaaaa-cd428df6"
    ctx = _gate_text(f"git push origin HEAD:refs/heads/{name}", f"HEAD -> {name}")
    assert f"push 감지 ({name})" in ctx and f"ci_watch.py HEAD {name} --quick" in ctx
    assert "CI 가 돌지 않는다" not in ctx and "check_deploy_drift" not in ctx


def test_이미_통과한_커밋을_올렸으면_성능_검사와_배포만_보라고_한다() -> None:
    spec = importlib.util.spec_from_file_location("post_push_watch_under_test", REPO_ROOT / HOOK)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    sha = "a" * 40
    passed, usual = hook._ci_gate_message("deploy", sha), hook._ci_gate_message("deploy")
    assert sha in passed and "perf-gate (staging)" in passed and "check_deploy_drift.py" in passed and "ci_watch.py" not in passed
    assert "ci_watch.py" in usual and "perf-gate" not in usual
    names = [p.read_text(encoding="utf-8").splitlines()[0] for p in (REPO_ROOT / ".github/workflows").glob("*.yml")]
    assert "name: perf-gate (staging)" in names  # 안내에 적은 검사 이름이 실제로 있다


def test_deploy_and_unnamed_pushes_keep_the_deploy_gate() -> None:
    """deploy 로 가는 푸시와 가지를 적지 않은 푸시는 지금처럼 deploy 게이트(CI + 배포 확인)를 받는다."""
    for command, pushed in (("git push origin deploy", "deploy -> deploy"),
                            ("git push origin HEAD:deploy", "HEAD -> deploy"),
                            ("git push", "deploy -> deploy"),
                            ("git push origin HEAD", "deploy -> deploy"),
                            ("git push origin deploy harness-cleanup-1130", "deploy -> deploy")):
        ctx = _gate_text(command, pushed)
        assert "push 감지 (deploy)" in ctx and "check_deploy_drift.py" in ctx, command
        assert "`python tools/harness/ci_watch.py`" in ctx, command


def test_echo_payload_with_push_string_is_not_gated() -> None:
    """인용 페이로드 안의 'git push origin production' 은 push 아님(오탐 재현 3회 중 1)."""
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {
                "command": (
                    "echo '{\"tool_input\": {\"command\": \"git push origin production\"}}' "
                    "| python .claude/hooks/guard_shell.py"
                )
            },
            "tool_response": {"stdout": ""},
        }
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == ""


def test_python_c_quoted_push_is_not_gated() -> None:
    """python -c 인용 문자열 안의 push 는 실제 push 명령이 아니므로 미주입."""
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "python -c \"print('git push origin production')\""},
            "tool_response": {"stdout": ""},
        }
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == ""


def test_dry_run_push_is_not_gated() -> None:
    """`git push --dry-run` 은 실제 반영 push 가 아니므로 게이트를 주입하지 않는다."""
    proc = _run_payload(
        {
            "tool_name": "Bash",
            "tool_input": {"command": "git push --dry-run origin deploy"},
            "tool_response": {"stdout": "To github.com (dry run)"},
        }
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == ""
