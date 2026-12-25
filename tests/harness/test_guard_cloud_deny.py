"""클라우드 세션의 셸 가드 — 답할 사람이 없으니 묻지 않고 까닭을 말하며 막는다(2026-12-25)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CLAUDE_HOOK = ".claude/hooks/guard_shell.py"


def _hook_output(command: str, remote: str | None) -> dict | None:
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_REMOTE"}
    if remote is not None:
        env["CLAUDE_CODE_REMOTE"] = remote
    proc = subprocess.run(
        [sys.executable, CLAUDE_HOOK], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        cwd=REPO_ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)["hookSpecificOutput"] if proc.stdout.strip() else None


@pytest.mark.parametrize(
    "command,label,way_out",
    [
        ("git push origin HEAD:$B", "푸시 대상을 읽을 수 없음", "git push origin HEAD:refs/heads/clean/<가지> 2>&1 | tail -2"),
        ("git checkout -- app.py", "checkout -- (작업 변경 폐기)", "git restore <파일>"),
        ("git reset --hard HEAD~1", "reset --hard(로컬 변경 폐기)", "git restore <파일>"),
        ("git add -f x.log", "git add 강제(ignored 파일 추적)", ""),
    ],
)
def test_ask_becomes_explained_deny_only_in_cloud(command: str, label: str, way_out: str) -> None:
    here = {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": f"[확인] {label}: {command}"}
    assert _hook_output(command, None) == here
    assert _hook_output(command, "false") == here
    cloud = _hook_output(command, "true")
    assert cloud["permissionDecision"] == "deny"
    reason = cloud["permissionDecisionReason"]
    assert reason.startswith(f"[차단] {label}: {command}\n클라우드에는 허락해 줄 사람이 없어서 묻지 않고 막았습니다.")
    assert way_out in reason
    assert reason.endswith("막았습니다.") is (not way_out)


def test_cloud_leaves_allow_and_deny_as_they_are() -> None:
    assert _hook_output("git status", "true") is None
    assert _hook_output("rm -rf /", "true") == _hook_output("rm -rf /", None)
