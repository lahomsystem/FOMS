"""셸 명령 앞뒤 훅의 읽기 명령 빠른 길(2026-12-15 사장님 결정 「읽기 명령은 훅 건너뛰기 (추천)」).

`ls` · `cat` · `grep` · `git log` 처럼 파일을 읽기만 하는 명령은 훅이 장부를 열지 않고 바로 끝낸다.
두 훅(`guard_shell.py` · `post_bash.py`)이 무거운 모듈을 불러오기 전에 이 파일만 불러
판별한다. 설계서 docs/specs/2026-12-11-mockup-fidelity-and-order-keeping_SPEC.md 훅 속도 절.

- `is_read_only(명령)` — 확실한 읽기 명령일 때만 참. 애매하면 거짓(예전 길로 다 돈다).
- `early(훅 이름)` — stdin 을 읽어 읽기 명령이면 걸린 시간만 적고 None(훅은 바로 끝낸다), 아니면 읽은 입력을
  돌려준다(훅이 그 입력으로 예전 길을 그대로 돈다). 명령 앞 훅은 빠른 길에서도 안전 가드 판정
  (`guard_policy.classify_command`)을 그대로 부르고, 통과가 아니면 예전 길로 넘긴다.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from typing import Any

_STARTED = time.perf_counter()
_HOOKS = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HOOKS))
_HARNESS = os.path.join(_ROOT, "tools", "harness")
if _HARNESS not in sys.path:
    sys.path.insert(0, _HARNESS)

import shell_shape  # noqa: E402

# 옵션 걱정 없이 읽기만 하는 명령.
_PLAIN = frozenset({
    "ls", "cat", "head", "tail", "wc", "grep", "pwd", "echo", "which", "stat", "diff", "cut", "tr",
    "basename", "dirname", "realpath", "test", "[", "true",
})
# 옵션에 따라 쓰거나 다른 명령을 부를 수 있어 따로 보는 명령.
_CHECKED = frozenset({"cd", "rg", "find", "sed", "awk", "sort", "uniq", "date", "file", "git"})

_GIT_READ = frozenset({
    "log", "show", "diff", "status", "rev-parse", "ls-files", "cat-file", "blame", "merge-base", "describe",
    "grep", "ls-tree",
})
# 다른 프로그램을 부르는 옵션(`--ext-diff` · `git grep -O` 이 편집기를 띄움 등).
_GIT_READ_BAD = ("--output", "--ext-diff", "-O", "--open-files-in-pager")
# `git fetch` — 원격 추적 가지(refs/remotes)와 FETCH_HEAD 만 바꾸고 작업 파일은 건드리지 않는다(12-22, 읽기 git 명령의
# 빠른 길 놓침 2,062번 가운데 823번이 fetch). 내 가지를 옮기는 `src:dst` · `+` 와 명령을 부르는 `--upload-pack` ·
# 하위 저장소 작업 파일을 바꾸는 `--recurse-submodules` 등은 이 목록 밖이라 예전 길로 간다.
_GIT_FETCH_FLAGS = frozenset({
    "-q", "--quiet", "-v", "--verbose", "-p", "--prune", "-P", "--prune-tags", "-t", "--tags", "-n", "--no-tags",
    "--all", "--dry-run", "--no-recurse-submodules",
})
_GIT_BRANCH_FLAGS = frozenset({
    "--list", "-l", "-a", "--all", "-v", "-vv", "--verbose", "-r", "--remotes", "--show-current",
})
_GIT_BRANCH_VALUE = frozenset({"--contains", "--no-contains", "--merged", "--no-merged", "--points-at"})
_GIT_BRANCH_EQ = ("--sort=", "--format=", "--contains=", "--no-contains=", "--merged=", "--no-merged=",
                  "--points-at=", "--color=", "--column=")
_FIND_BAD = frozenset({"-delete", "-exec", "-execdir", "-ok", "-okdir", "-fprint", "-fprint0", "-fprintf", "-fls"})
_SED_SHORT = set("nErsuz")
_SED_LONG = frozenset({"--quiet", "--silent", "--regexp-extended", "--separate", "--unbuffered", "--null-data"})
_SED_ADDR = r"(?:\d+(?:~\d+)?|\$|/(?:[^/\\\n]|\\.)*/[IM]*)"
_SED_SCRIPT = re.compile(
    rf"\s*{_SED_ADDR}?(?:\s*,\s*(?:{_SED_ADDR}|[+~]\d+))?\s*!?\s*(?:[p=lF]|[qQ]\s*\d*)\s*"
    rf"(?:[;\n]\s*{_SED_ADDR}?(?:\s*,\s*(?:{_SED_ADDR}|[+~]\d+))?\s*!?\s*(?:[p=lF]|[qQ]\s*\d*)\s*)*;?\s*"
)
_AWK_BAD = re.compile(r"[>|@]|system|getline")
_REDIRECT_OK = re.compile(r">>?(?:&\d|\s*/dev/null)(?=$|[\s;|&])")
_NAME = re.compile(r"^(?:[A-Za-z_][\w-]*|\[)$")
# 옵션처럼 보이는 파일 이름으로 바뀔 수 있는 글자(`-de*` → `-delete`). 옵션이 위험한 명령에서만 막는다.
_GLOB = set("*?[")


def _scan(command: str) -> bool:
    """원문을 따옴표 상태를 따라 훑어, 읽기로 볼 수 없는 꼴이 있으면 거짓."""
    i, n = 0, len(command)
    quote = ""
    while i < n:
        ch = command[i]
        if quote == "'":
            if ch == "'":
                quote = ""
        elif quote == '"':
            if ch in "$`":
                return False
            if ch == "\\":
                i += 1
            elif ch == '"':
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch in "$`\\(){}<":
            return False
        elif ch == ">":
            m = _REDIRECT_OK.match(command, i)
            if not m:
                return False
            i = m.end()
            continue
        elif ch == "&":
            nxt = command[i + 1:i + 2]
            if nxt == "&":
                i += 2
                continue
            if nxt != ">":  # `&>/dev/null` 만 받는다(`>&1` 은 위 `>` 에서 통째로 넘어간다)
                return False
        i += 1
    return not quote


def _words(tokens: list[str]) -> list[str]:
    """허용된 돌림(`2>&1` · `>/dev/null` · `2> /dev/null`)을 빼고 따옴표를 벗긴 낱말들."""
    out: list[str] = []
    skip = False
    for tok in tokens:
        if skip:
            skip = False
            continue
        if ">" in tok and not tok.startswith(("'", '"')):
            head, _, tail = tok.partition(">")
            tail = tail.lstrip(">")
            if head not in ("", "1", "2", "&"):
                return ["\0"]  # `ls>x` 같은 붙은 꼴 — 읽기로 보지 않는다
            if tail == "":
                skip = True  # 다음 낱말이 /dev/null(원문 훑기에서 이미 확인)
            continue
        out.append(shell_shape.strip_quotes(tok))
    return out


def _short_has(args: list[str], letters: str) -> bool:
    return any(a.startswith("-") and not a.startswith("--") and set(a[1:]) & set(letters) for a in args)


def _sed_ok(args: list[str]) -> bool:
    quiet = False
    scripts: list[str] = []
    files: list[str] = []
    it = iter(args)
    for a in it:
        if a in ("-e", "--expression"):
            scripts.append(next(it, ""))
        elif a.startswith("--expression="):
            scripts.append(a.split("=", 1)[1])
        elif a in ("-n", "--quiet", "--silent"):
            quiet = True
        elif a in _SED_LONG:
            continue
        elif a.startswith("--"):
            return False
        elif a.startswith("-") and len(a) > 1:
            if not set(a[1:]) <= _SED_SHORT:
                return False
            quiet = quiet or "n" in a
        else:
            files.append(a)
    if not scripts:
        if not files:
            return False
        scripts.append(files.pop(0))
    return quiet and all(_SED_SCRIPT.fullmatch(s) for s in scripts)


def _awk_ok(args: list[str]) -> bool:
    it = iter(args)
    program = None
    for a in it:
        if a in ("-F", "-v"):
            next(it, None)
        elif a.startswith(("-F", "-v")) and len(a) > 2:
            continue
        elif a.startswith("-"):
            return False
        elif program is None:
            program = a
    return program is not None and not _AWK_BAD.search(program)


def _git_branch_ok(args: list[str]) -> bool:
    listing = any(a in ("--list", "-l") for a in args)
    after_value = False
    for a in args:
        if after_value:
            after_value = False
            continue
        if a in _GIT_BRANCH_VALUE:
            after_value = True
        elif a in _GIT_BRANCH_FLAGS or a.startswith(_GIT_BRANCH_EQ):
            continue
        elif a.startswith("-") or not listing:
            return False
    return True


def _git_ok(args: list[str]) -> bool:
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--no-pager":
            i += 1
        elif a == "-C" and i + 1 < len(args):
            i += 2
        else:
            break
    if i >= len(args):
        return False
    sub, rest = args[i], args[i + 1:]
    if sub in _GIT_READ:
        return not any(r.startswith(_GIT_READ_BAD) for r in rest)
    if sub == "fetch":
        return all(r in _GIT_FETCH_FLAGS if r.startswith("-") else not (":" in r or r.startswith("+"))
                   for r in rest)
    if sub == "branch":
        return _git_branch_ok(rest)
    if sub == "remote":
        return all(r in ("-v", "--verbose") for r in rest)
    return False


def _segment_ok(segment: str) -> bool:
    tokens = shell_shape.tokenize(segment)
    words = _words(tokens)
    if not words or "\0" in words:
        return False
    name, args = words[0], words[1:]
    if not _NAME.match(name) or (name not in _PLAIN and name not in _CHECKED):
        return False
    if name != "git" and any(shell_shape.command_name([w]) == "git" for w in args):
        return False  # `echo git push` 처럼 안전 가드가 따로 보는 꼴은 예전 길로
    if name in _CHECKED and name != "cd" and any(_GLOB & set(t) for t in tokens[1:] if not t.startswith(("'", '"'))):
        return False
    if name == "cd":
        return len(args) <= 1 and not any(a.startswith("-") for a in args)
    if name == "rg":
        return not any(a.startswith("--pre") for a in args)
    if name == "find":
        return not any(a in _FIND_BAD for a in args)
    if name == "sed":
        return _sed_ok(args)
    if name == "awk":
        return _awk_ok(args)
    if name == "sort":
        return not _short_has(args, "o") and not any(a.startswith(("--output", "--compress")) for a in args)
    if name == "uniq":
        return len([a for a in args if not a.startswith("-")]) <= 1
    if name == "date":
        return not _short_has(args, "s") and not any(a.startswith("--set") for a in args)
    if name == "file":
        return not _short_has(args, "C") and not any(a.startswith("--compile") for a in args)
    if name == "git":
        return _git_ok(args)
    return True


def is_read_only(command: Any) -> bool:
    """파일을 읽기만 하는 것이 확실한 명령이면 참. 모르는 꼴 · 애매한 꼴은 모두 거짓."""
    if not isinstance(command, str) or not command.strip():
        return False
    text = command.replace("\r\n", "\n").replace("\r", "\n")
    if ".proxy.rlwy.net" in text.lower() or not _scan(text):
        return False
    try:
        segments = shell_shape.split_segments(text)
    except Exception:  # noqa: BLE001 — 못 나누면 읽기로 보지 않는다
        return False
    return bool(segments) and all(_segment_ok(s) for s in segments)


# ---------------------------------------------------------------- 훅 들머리

def _read_payload() -> dict[str, Any]:
    """`shared_utils.read_stdin_json` 과 같게 읽는다(그 모듈을 불러오지 않으려고 따로 둔다)."""
    try:
        buffer = getattr(sys.stdin, "buffer", None)
        raw = buffer.read() if buffer is not None else sys.stdin.read()
        if not raw:
            return {}
        text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
        data = json.loads(text)
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _guard_allows(payload: dict[str, Any], command: str) -> bool:
    """안전 가드 판정은 빠른 길에서도 그대로 한다. 통과일 때만 참, 고장 나면 거짓(예전 길이 다시 판정한다)."""
    try:
        from guard_policy import classify_command  # type: ignore[import-not-found]

        cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else None
        decision, _label = classify_command(command, project_root=_ROOT,
                                            session_id=str(payload.get("session_id") or "unknown"), cwd=cwd)
        return decision == "allow"
    except Exception:  # noqa: BLE001
        return False


def note_time(hook: str, payload: dict[str, Any], command: str, fast: bool = False) -> None:
    """이 사건에 걸린 시간을 적는다. 빠른 길로 끝난 사건은 `fast` 칸을 단다."""
    try:
        import hook_timing  # type: ignore[import-not-found]
        import order_ledger as ol  # type: ignore[import-not-found]

        sid = payload.get("session_id")
        with ol.session_scope(sid):
            hook_timing.record(ol.tasks_root() / "_log", hook, sid, (time.perf_counter() - _STARTED) * 1000,
                               "git" in command.lower(), fast=fast, command=command)
    except Exception:  # noqa: BLE001 — 시간 적기가 훅을 깨면 안 된다
        pass


def early(hook: str) -> dict[str, Any] | None:
    """stdin 을 읽어 읽기 명령이면 시간만 적고 None, 아니면 읽은 입력을 돌려준다. 예외를 내지 않는다."""
    payload = _read_payload()
    try:
        command = (payload.get("tool_input") or {}).get("command", "")
        if not is_read_only(command):
            return payload
        if hook == "bash_pre" and not _guard_allows(payload, command):
            return payload
        if hook == "bash_post" and "MERGED" in str(payload.get("tool_response")):
            return payload  # 뒤에서 돌린 운영 병합의 결과를 이제 읽은 것일 수 있다(`keep/merge_note.py`)
        note_time(hook, payload, command, fast=True)
        return None
    except Exception:  # noqa: BLE001 — 판별이 깨지면 예전 길로
        return payload
