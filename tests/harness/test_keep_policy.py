"""셸로 말씀 장부를 고치거나 지우는 명령 막기(`order_ledger_policy.py`).

명령은 판정 함수에 글로만 넣는다. 여기 적힌 명령을 실제로 돌리는 시험은 없다.
"""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from keep_support import REPO, SID

import guard_policy
import order_ledger_policy as policy

DENY = ("deny", policy.LABEL)
T = "docs/harness/runtime/tasks"
MAIN = f"C:/DEV/FOMS/{T}"
WINDOWS = MAIN.replace("/", "\\")

BLOCKED = [
    # 장부 자리와 그 위 폴더를 지우거나 옮기기
    f"rm -rf {T}/_sessions/abc", f'rm -f "{MAIN}/_heads/abc.head"', f"rm {T}/_sessions/abc/owner.jsonl {T}/_log/keep.log",
    f"rm -rf {T}", f"rm -rf {T}/", f"rm -rf {T}/*", f"rm -rf {T}/{{_sessions,_heads}}", "rm -rf docs/harness/runtime", "rm -rf ./docs/harness",
    f"rmdir {T}/_log", f"unlink {T}/_heads/abc.head", f"mv {T}/_sessions C:/tmp/old", f"mv {T} C:/tmp/old", f"mv new.jsonl {T}/_sessions/abc/owner.jsonl",
    f"Remove-Item -Recurse -Force '{WINDOWS}\\_sessions'", f"find {T}/_sessions -name '*.jsonl' -delete", f"find {T}/_sessions -mtime +3 -exec rm -rf {{}} +",
    f"rm -rf '{MAIN.upper()}/_SESSIONS'",
    # 장부 자리에 쓰기
    f"echo x > {T}/_sessions/abc/owner.jsonl", f"echo x >> {T}/_sessions/abc/owner.jsonl", f"echo x >| {T}/_heads/abc.head", f"ls 2> {T}/_log/a.txt",
    f"ls &> '{T}/_log/a.txt'", f"cat a.txt | tee -a {T}/_log/hook_errors.jsonl", f"sed -i 's/가/나/' {T}/_sessions/abc/owner.jsonl",
    f"sed -n -i.bak 1p {T}/_sessions/abc/owner.jsonl", f"perl -pi -e s/a/b/ {T}/_sessions/abc/owner.jsonl", f"truncate -s 0 {T}/_log/keep.log",
    f"cp old.jsonl {T}/_sessions/abc/owner.jsonl", f"cp old.jsonl {T}/_sessions/abc/owner.jsonl &> /dev/null", f"dd if=/dev/null of={T}/_heads/abc.head",
    f"sed --in-place=.bak s/a/b/ {T}/_sessions/abc/owner.jsonl", f"find C:/tmp/old -name '*.jsonl' -exec cp {{}} {T}/_sessions/abc/ \\;",
    # 돌아서 가리키기
    f"cd {T}/_sessions && rm -rf abc", f"cd C:/DEV/FOMS\ncd {T}\nrm -rf _sessions", f"cd {T}/w-1222-aaaa && rm -rf ../_sessions", f"( cd {T} && rm -rf _log )",
    f"D={T}/_sessions; rm -rf $D/abc", f'export D={T} && rm -rf "${{D}}/_heads"', f'for d in {T}/_sessions/*; do rm -rf "$d"; done',
    f"rm -rf \\\r\n  {T}/_sessions", "cd docs/harness && cd runtime/tasks && rm -rf _sessions", f"D={T}/_sessions; echo x > $D/abc/owner.jsonl",
    f"case $1 in a) ls;; esac; rm -rf {T}/_sessions",
    # 다른 명령에 싸기
    f"bash -c 'rm -rf {T}/_sessions'", f"echo $(rm -rf {T}/_sessions)", f"if true; then rm -rf {T}/_sessions; fi", f"ls && timeout 5 rm -rf {T}/_sessions",
    f"cd {T} && echo $(rm -rf _sessions)", f"D={T}/_sessions; echo $(rm -rf $D)", f"cd {T} && bash -c 'rm -rf _sessions'", f'D={T}/_sessions; bash -c "rm -rf $D"',
    # 붙임글을 셸에 먹이거나, 붙임글처럼 보일 뿐인 것
    f"cat <<EOF | bash\nrm -rf {T}/_sessions\nEOF", f"sh <<'EOF'\nrm -rf {T}/_sessions\nEOF", f"cat <<<rm\nrm -rf {T}/_sessions\nrm",
    f"echo $((1<<N))\nrm -rf {T}/_sessions\nN", f'echo "a <<b"\nrm -rf {T}/_sessions',
]

PASSING = [
    # 읽기와 밖으로 베끼기
    f"cat {T}/_sessions/abc/owner.jsonl", f"ls -la {T}", f"tail -5 {T}/_log/hook_ms.log | head -2", f"grep -rn 말씀 {T}/_sessions 2>/dev/null",
    f"wc -l {T}/_sessions/*/owner.jsonl > C:/tmp/count.txt", f"wc -l < {T}/_sessions/abc/owner.jsonl", f"cp -r {T}/_sessions C:/tmp/backup", f"cp {T}/_sessions/abc/owner.jsonl .",
    f"dd if={T}/_heads/abc.head of=C:/tmp/a.txt",
    f"sed -n 1,5p {T}/_sessions/abc/owner.jsonl", f"find {T}/_sessions -name '*.jsonl'", f"find {T} -name owner.jsonl -exec wc -l {{}} +",
    # 옛 카드 폴더 · 다른 폴더
    f"cp shot.png {T}/w-1222-aaaa/shots/", f"mv a.png {T}/w-1222-aaaa/", f"echo x > {T}/w-1222-aaaa/memo.md", f"rm {T}/w-1222-aaaa/shots/a.png",
    f"rm -rf {T}/w-1201-bbbb", "rm -rf tests/harness/__pycache__", "rm docs/harness/policy/old.md", "echo x > docs/harness/runtime/a.txt",
    "cp memo.md docs/harness/", "mv memo.md docs/harness/",
    # 글로만 나오는 것
    f'echo "rm -rf {T}/_sessions"', f"grep -n 'rm -rf {T}/_sessions' a.md", f"ls # rm -rf {T}/_sessions", f"echo 'a > {T}/_sessions/b'",
    f"cat > memo.md <<'EOF'\nrm -rf {T}/_sessions\nEOF", f"cat > memo.md <<-EOF\n\trm -rf {T}/_sessions\n\tEOF", f"cat > push.md <<'EOF'\nrm -rf {T}/_sessions\nEOF",
    # 폴더를 나오거나 괄호를 닫은 뒤에 하는 일
    f"(cd {T}/_sessions && (cd abc && ls)); rm a.txt", f"( (ls && pwd); cd {T}/_sessions && ls); rm a.txt", f"D=C:/tmp/a; (D={T}/_sessions; ls $D); rm -rf $D/abc",
    f"(cd {T}/_sessions && ls); rm a.txt", f"cd {T}/_sessions && ls; cd -; rm a.txt", f"cd {T}/_sessions && ls && cd C:/tmp && rm a.txt",
    f"pushd {T}/_sessions && ls && popd && rm a.txt", f"D=C:/tmp/a; echo D={T}/_sessions; rm -rf $D/abc",
    # 정리하는 도구
    "python tools/harness/order_ledger_keep.py prune", "python tools/harness/order_ledger_keep.py verify",
]


@pytest.mark.parametrize("command", BLOCKED)
def test_commands_that_change_the_ledger_are_blocked(command):
    assert guard_policy.classify_command(command) == DENY


@pytest.mark.parametrize("command", [
    *(f"{name} {T}/_sessions/abc" for name in ("rm", "rmdir", "unlink", "shred", "del", "erase", "rd", "Remove-Item", "ri",
                                               "tee", "truncate", "Set-Content", "Add-Content", "Out-File", "Clear-Content")),
    *(f"{name} {T}/_sessions/abc C:/tmp/old" for name in ("mv", "move", "ren", "Move-Item", "mi", "Rename-Item")),
    *(f"{name} C:/tmp/new {T}/_sessions/abc" for name in ("cp", "copy", "Copy-Item", "install", "rsync", "ln", "mv", "Move-Item"))])
def test_every_command_name_that_changes_files(command):
    """지우기 · 쓰기 · 옮기기 · 베껴 넣기. 이름마다 하나씩 본다."""
    assert guard_policy.classify_command(command) == DENY


@pytest.mark.parametrize("command", [
    *(f"{go} {T} && rm -rf _sessions" for go in ("cd", "cd -P", "pushd", "chdir", "Set-Location", "Set-Location -Path")),
    *(f'{word} D={T} && rm -rf "$D/_heads"' for word in ("export", "local", "readonly", "declare"))])
def test_every_way_to_move_or_to_name_is_followed(command):
    """폴더를 옮기거나 이름에 경로를 넣어 둔 뒤에 지우는 것. 쓰는 말마다 하나씩 본다."""
    assert guard_policy.classify_command(command) == DENY


@pytest.mark.parametrize("command", PASSING)
def test_other_commands_pass(command):
    """읽는 명령과, 이름만 비슷하거나 글로만 나오는 명령은 지나간다."""
    assert guard_policy.classify_command(command) == ("allow", "")


@pytest.mark.parametrize("command, cwd, want", [
    ("rm -rf abc", f"{MAIN}/_sessions", DENY), ("echo x > owner.jsonl", f"{WINDOWS}\\_sessions\\abc", DENY), ("rm -rf _heads", MAIN, DENY),
    ("rm -rf ../_sessions", f"{MAIN}/w-1222-aaaa", DENY), ("rm -rf tasks", "C:/DEV/FOMS/docs/harness/runtime", DENY),
    ("cat owner.jsonl", f"{MAIN}/_sessions/abc", ("allow", "")), ("cd C:/tmp && rm a.txt", f"{MAIN}/_sessions", ("allow", "")),
    ("rm a.png", f"{MAIN}/w-1222-aaaa", ("allow", "")), ("rm /tmp/a.txt ~/b.txt $OUT/c.txt", f"{MAIN}/_sessions", ("allow", ""))])
def test_paths_are_read_from_the_folder_the_command_runs_in(command, cwd, want):
    assert guard_policy.classify_command(command, cwd=cwd) == want


def test_a_command_that_would_only_be_asked_about_is_blocked():
    """다른 규칙이 '물어보기'로 본 명령이라도 장부를 지우면 막는다. 다른 규칙이 막은 것은 그대로 막힌다."""
    assert guard_policy.classify_command("git reset --hard")[0] == "ask"
    assert guard_policy.classify_command(f"git reset --hard && rm -rf {T}/_sessions") == DENY
    assert guard_policy.classify_command(f"git clean -fd {T}")[0] == "deny"
    assert guard_policy.classify_command("rm -rf /")[0] == "deny"


@pytest.mark.parametrize("how", ["없음", "글이 깨짐", "부르면 고장", "이상한 답"])
def test_when_the_rule_is_missing_or_broken_the_rest_still_works(monkeypatch, tmp_path, how):
    """이 규칙 하나가 깨졌다고 모든 명령이 막히거나 물음이 되면 안 된다. 다른 판정은 그대로 나온다."""
    if how == "없음":
        monkeypatch.setitem(sys.modules, "order_ledger_policy", None)
    elif how == "글이 깨짐":
        (tmp_path / "order_ledger_policy.py").write_text("def (", encoding="utf-8")
        monkeypatch.delitem(sys.modules, "order_ledger_policy")
        monkeypatch.syspath_prepend(str(tmp_path))
    else:
        monkeypatch.setattr(policy, "classify_order_ledger", lambda command, cwd: 1 / 0 if how == "부르면 고장" else None)
    assert guard_policy.classify_command("ls -la") == ("allow", "")
    assert guard_policy.classify_command(f"rm -rf {T}/_sessions/abc") == ("allow", "")
    assert guard_policy.classify_command("rm -rf /")[0] == "deny"
    assert guard_policy.classify_command("git reset --hard")[0] == "ask"


@pytest.mark.parametrize("command", ["", None, 5, "harness (((", "harness ' \" $(", "harness " + "(" * 200, "harness <<EOF", "harness \udc80 >", f"cd {T} )))) && ls"])
def test_odd_text_is_not_blocked(command):
    assert guard_policy.classify_command(command)[0] == "allow"


def test_deep_nesting_ends():
    """겹겹이 싼 명령도 정한 깊이까지만 편다."""
    inner = f"rm -rf {T}/_sessions"
    assert policy.classify_order_ledger(f"echo $(echo $(echo $({inner})))")[0] == "deny"
    for _ in range(40):
        inner = f"echo $({inner})"
    assert policy.classify_order_ledger(inner)[0] == "allow"


def test_what_the_person_sees_when_blocked():
    """진짜 훅을 띄워 본다. 막은 까닭과 대신 쓸 도구가 함께 보인다."""
    def hook(command: str) -> str:
        payload = {"hook_event_name": "PreToolUse", "session_id": SID, "tool_name": "Bash", "tool_input": {"command": command}}
        done = subprocess.run([sys.executable, ".claude/hooks/guard_shell.py"], cwd=REPO, input=json.dumps(payload), capture_output=True,
                              encoding="utf-8", timeout=60, check=True)
        return done.stdout.strip()

    shown = json.loads(hook(f"rm -rf {T}/_sessions/abc"))["hookSpecificOutput"]
    assert shown["permissionDecision"] == "deny"
    assert shown["permissionDecisionReason"] == ("[차단] 말씀 장부를 셸로 고치거나 지우는 명령(오래된 창 정리는 python tools/harness/order_ledger_keep.py prune): "
                                                 f"rm -rf {T}/_sessions/abc")
    assert hook(f"cat {T}/_sessions/abc/owner.jsonl") == ""
