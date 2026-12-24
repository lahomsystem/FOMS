"""읽기 명령 빠른 길(2026-12-15 사장님 결정 「읽기 명령은 훅 건너뛰기 (추천)」).

- `bash_fast.is_read_only` 가 확실한 읽기 명령만 참으로 보는지. 쓰거나 다른 명령을 부를 수 있는 꼴은 모두 거짓이다.
- 읽기 견본은 모두 안전 가드에서도 통과라서, 빠른 길이 가드 판정을 바꾸지 않는지.
- 실제 훅 프로세스 둘(`guard_shell.py` · `post_bash.py`)이 읽기 명령에서는 장부를 건드리지 않고 걸린 시간만 적는지.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from keep_support import REPO, SID, env, given  # noqa: F401 — env 는 시험 준비물

import bash_fast
import hook_timing
from guard_policy import classify_command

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

HOOKS = {"bash_pre": ("guard_shell.py", "PreToolUse"), "bash_post": ("post_bash.py", "PostToolUse")}


def run_hook(env, name: str, command: str, out: str = "") -> str:
    script, event = HOOKS[name]
    payload = given("edit_bash_post", hook_event_name=event, tool_input={"command": command},
                    tool_response={"stdout": out, "stderr": "", "interrupted": False})
    if name == "bash_pre":
        del payload["tool_response"]
    done = subprocess.run([sys.executable, str(REPO / ".claude" / "hooks" / script)], cwd=env.main,
                          input=json.dumps(payload, ensure_ascii=False).encode("utf-8"), capture_output=True, timeout=60)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return done.stdout.decode("utf-8", "replace").strip()


def times(env) -> list[tuple]:
    return [(r["hook"], r.get("fast", False), r["git"], r["session"]) for r in hook_timing.read(env.root / "_log")]


def test_a_read_command_only_notes_the_time(env):
    for name in HOOKS:
        assert run_hook(env, name, "git log -1") == ""
    assert times(env) == [("bash_pre", True, True, SID), ("bash_post", True, True, SID)]
    assert [p.name for p in env.root.rglob("*") if p.is_file()] == [hook_timing.FILE_NAME]


def test_another_command_takes_the_full_road(env):
    for name in HOOKS:
        assert run_hook(env, name, "python -c pass") == ""
    assert times(env) == [("bash_pre", False, False, SID), ("bash_post", False, False, SID)]


def test_a_merge_seen_in_the_result_of_a_read_command_takes_the_full_road(env):
    """뒤에서 돌린 운영 병합은 결과 파일을 `cat` 으로 읽을 때에야 드러난다."""
    run_hook(env, "bash_post", "cat out.txt", "state: MERGED")
    run_hook(env, "bash_post", "cat out.txt", "state: OPEN")
    assert [fast for _, fast, *_ in times(env)] == [False, True]


@pytest.mark.parametrize("command", [
    "git push origin production", "ls && git push origin production", "cat f; git push origin production",
])
def test_the_push_guard_still_fires(env, command):
    out = json.loads(run_hook(env, "bash_pre", command))
    assert out["hookSpecificOutput"]["permissionDecision"] in ("ask", "deny")
    assert [fast for _, fast, *_ in times(env)] == [False]
