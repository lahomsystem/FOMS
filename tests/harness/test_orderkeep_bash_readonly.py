"""읽기 명령 빠른 길 시험(2026-12-15 사장님 결정 「읽기 명령은 훅 건너뛰기 (추천)」).

설계서 docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md 훅 속도 절.

- `bash_fast.is_read_only` 가 확실한 읽기 명령만 참으로 보고, 쓰거나 다른 명령을 부를 수 있는 꼴은 모두 거짓으로 보는지.
- 읽기 견본은 모두 안전 가드(`guard_policy.classify_command`)에서도 통과라서, 빠른 길이 가드 판정을 바꾸지 않는지.
- 실제 훅 프로세스 셋(`guard_shell.py` · `post_bash.py` · `order_hook.py bash_fail`)이 읽기 명령에서는 장부를 건드리지 않고
  걸린 시간만 `fast` 칸과 함께 적는지, 읽기가 아닌 명령은 예전 길을 다 도는지, 운영 올리기 같은 가드가 그대로 걸리는지.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from order_replay_support import (  # noqa: F401  (repo_template 은 env 가 쓰는 도구)
    SID, big_card, env, fx, repo_template,
)

REPO = Path(__file__).resolve().parents[2]
HOOKS = REPO / ".claude" / "hooks"
for extra in (HOOKS, REPO / "tools" / "harness"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import bash_fast  # noqa: E402
from guard_policy import classify_command  # noqa: E402

READ = [
    "ls", "ls -la docs", "pwd", "git log -1", "git log --oneline -5", "git --no-pager log -3",
    "git -C /c/tmp/x log -1", "git status --short", "git diff HEAD~1 --stat 2>&1", "git show HEAD:app.py | head",
    "git rev-parse HEAD", "git branch -a", "git branch --list 'session/*'", "git branch --contains abc",
    "git remote -v", "git ls-files | grep x", "git cat-file -p HEAD", "git blame -L 1,5 f", "git merge-base HEAD origin/deploy",
    "git describe --tags", "cd /c/tmp/x && git status --short", "cat a.txt | head -5", "grep -rn foo tools | wc -l",
    "grep -E 'a|b' f", "rg -n 'def x' tools", "find . -name '*.py' -type f", "sed -n '1,20p' a.py",
    "sed -n '/foo/,/bar/p' a.py", "sed -n '$p' f", "awk -F: '{print $1}' f", "sort a | uniq -c", "date +%F", "echo hi",
    "echo 'a > b'", "ls 2>/dev/null", "ls > /dev/null 2>&1", "ls &>/dev/null", "wc -l a b; pwd", "which python",
    "test -f a && echo y", "[ -f a ] && echo y", "diff a b", "tail -n 20 f", "cut -d, -f1 f | tr a b", "stat f", "file f",
    "basename a/b", "dirname a/b", "realpath .", "uniq f", "true", "ls\nls -la",
    "git fetch", "git fetch -q origin deploy", "git fetch --prune origin", "git fetch -q origin production deploy",
    "cd /c/DEV/FOMS && git fetch -q origin production && git log --oneline -3 origin/production",
    "git grep -n foo origin/deploy -- docs", "git ls-tree -r HEAD --name-only",
]
NOT_READ = [
    "", "ls > out", "ls >> out", "ls 'a'>out", "echo x>/dev/nullx", "ls | tee f", "echo $(rm x)", "echo `rm x`",
    "cat <<EOF\nx\nEOF", "sed -i 's/a/b/' f", "sed 's/a/b/' f", "sed -n 's/a/b/w x' f", "sed -n '1p;w x' f",
    "find . -delete", "find . -exec rm {} ;", "find . -fprint x", "find . -name x -de*", "ls | xargs rm",
    "git commit -m x", "git push", "git push origin production", "git checkout x", "git reset --hard", "git branch -D x",
    "git branch foo", "git stash list", "git remote add x y",
    "git fetch origin deploy:deploy", "git fetch origin +deploy", "git fetch --upload-pack=sh origin",
    "git fetch --recurse-submodules origin", "git fetch --set-upstream origin x", "git fetch -u origin deploy:deploy",
    "git grep -O vim foo", "git grep --open-files-in-pager=vim foo", "git fetch origin && git merge origin/deploy", "git -c core.pager=x log",
    "git diff --output=x", "git log --ext-diff", "python -c pass", "rm x", "mv a b", "cp a b",
    "awk '{print > \"f\"}' a", "awk 'BEGIN{system(\"rm x\")}'", "sort -o f a", "sort -uo f a", "uniq a b", "date -s 2020",
    "file -C -m x", "rg --pre=sh x", "echo git push", "X=1 ls", "/bin/rm x", "ls & rm x", "ls &", "(rm x)", "echo $HOME",
    'echo "$HOME"', "ls\\\n -la", "ls; rm x", "cat a && python b.py", "git status; git add .", "echo hi | sh",
    "cd a b", "grep x f |& tee y", "ls {a,b}", "curl a.proxy.rlwy.net", "ls -la; git push origin deploy",
]


@pytest.mark.parametrize("command", READ)
def test_read_only_samples_are_read(command):
    assert bash_fast.is_read_only(command), command


@pytest.mark.parametrize("command", NOT_READ)
def test_writing_or_calling_samples_are_not_read(command):
    assert not bash_fast.is_read_only(command), command


def test_read_samples_are_allowed_by_safety_guard():
    """빠른 길에서도 가드를 부르지만, 읽기로 보는 꼴이 가드에서 통과인지도 따로 지킨다."""
    asked = {c: classify_command(c, project_root=str(REPO), session_id="s") for c in READ}
    assert all(d == "allow" for d, _ in asked.values()), {c: v for c, v in asked.items() if v[0] != "allow"}


# ---------------------------------------------------------------- 실제 훅 프로세스

SCRIPTS = {
    "bash_pre": ([".claude/hooks/guard_shell.py"], "PreToolUse", {}),
    "bash_post": ([".claude/hooks/post_bash.py"], "PostToolUse",
                  {"tool_response": {"stdout": "", "stderr": "", "interrupted": False}}),
    "bash_fail": ([".claude/hooks/order_hook.py", "bash_fail"], "PostToolUseFailure", {"error": "Exit code 1"}),
}


def _run_hook(env, name: str, command: str) -> str:
    argv, event, extra = SCRIPTS[name]
    payload = fx(env, "bash", hook_event_name=event, tool_input={"command": command}, **extra)
    done = subprocess.run([sys.executable, str(REPO / argv[0]), *argv[1:]],
                          input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                          cwd=env.repo, capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return done.stdout.decode("utf-8", "replace").strip()


def _ledger(env) -> dict[str, bytes]:
    """장부 폴더 사진(걸린 시간 기록만 뺀다)."""
    root = env.tasks
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and p.name != "hook_ms.log"}


def _times(env) -> list[dict]:
    path = env.tasks / "_log" / "hook_ms.log"
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []


@pytest.mark.parametrize("env", ["log"], indirect=True)
def test_read_command_skips_ledger_and_notes_fast_time(env):
    big_card(env)  # 큰 일 카드 창 — 예전 길이면 앞 기록 · git status 사진을 남긴다
    before, seen = _ledger(env), len(_times(env))
    for name in SCRIPTS:
        assert _run_hook(env, name, "git log -1") == ""
    assert _ledger(env) == before
    rows = _times(env)[seen:]
    assert [(r["hook"], r.get("fast"), r.get("git"), r["session"]) for r in rows] == [
        ("bash_pre", True, True, SID), ("bash_post", True, True, SID), ("bash_fail", True, True, SID)]


@pytest.mark.parametrize("env", ["log"], indirect=True)
def test_non_read_command_runs_full_path(env):
    big_card(env)
    before, seen = _ledger(env), len(_times(env))
    assert _run_hook(env, "bash_pre", "python -c pass") == ""
    assert _ledger(env) != before  # 앞 기록이 남았다 = 예전 길을 돌았다
    for name in ("bash_post", "bash_fail"):
        _run_hook(env, name, "python -c pass")
    rows = _times(env)[seen:]
    assert [r["hook"] for r in rows] == ["bash_pre", "bash_post", "bash_fail"]
    assert not any(r.get("fast") for r in rows)


@pytest.mark.parametrize("env", ["log"], indirect=True)
def test_fast_path_writes_no_time_when_off(env):
    env.mp.setenv("FOMS_ORDER_GATE", "off")
    for name in SCRIPTS:
        assert _run_hook(env, name, "ls") == ""
    assert _times(env) == []


@pytest.mark.parametrize("env", ["log"], indirect=True)
@pytest.mark.parametrize("command", [
    "git push origin production", "ls && git push origin production", "cat f; git push origin production",
])
def test_push_guard_still_fires_through_hook_process(env, command):
    out = json.loads(_run_hook(env, "bash_pre", command))
    assert out["hookSpecificOutput"]["permissionDecision"] in ("ask", "deny")
    assert not any(r.get("fast") for r in _times(env))
