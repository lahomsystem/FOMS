"""셸로 말씀 장부를 고치거나 지우는 명령을 막는다(12-14 결정). `guard_policy.classify_command` 가 부른다.

막는 것은 둘이다.
- 장부 자리(`harness/runtime/tasks` 아래의 `_sessions` · `_heads` · `_log`)에 쓰는 명령: `>` · `tee` · `sed -i` · `cp` 의 받는 쪽
- 그 자리나 그 위 폴더(`docs/harness` 까지)를 지우거나 옮기는 명령: `rm` · `mv` · `find … -delete`

읽는 명령, 장부를 밖으로 베끼는 일, 옛 카드 폴더(`tasks/w-…`)에 사진을 넣는 일은 지나간다. 실수를 막는 규칙이라 글자만 본다.
앞에 나온 `cd` 와 `이름=값` 은 따라가지만, 파이썬으로 고치는 일과 `xargs` 가 넘겨받는 이름은 보지 않는다.
`git clean -f` 는 `guard_policy` 가 이미 막는다.

`simple_commands` 는 병합 명령을 찾는 `.claude/hooks/keep/merge_note.py` 도 쓴다.
"""

from __future__ import annotations

import posixpath
import re
from collections.abc import Iterator

from shell_payload import shell_c_payload
from shell_shape import (
    ENV_ASSIGN_RE,
    command_name,
    extract_substitutions,
    reduce_wrappers,
    shape_tokens,
    split_segments,
    strip_quotes,
    strip_shell_grouping,
    tokenize,
)

LABEL = "말씀 장부를 셸로 고치거나 지우는 명령(오래된 창 정리는 python tools/harness/order_ledger_keep.py prune)"
MAX_DEPTH = 5  # `bash -c "bash -c …"` 를 몇 겹까지 펴는가

_INSIDE = "harness/runtime/tasks/_"
_ABOVE = ("docs/harness", "harness/runtime", "harness/runtime/tasks")

_REMOVE = {"rm", "rmdir", "unlink", "shred", "del", "erase", "rd", "remove-item", "ri"}
_MOVE = {"mv", "move", "ren", "move-item", "mi", "rename-item"}         # 마지막 낱말이 받는 쪽
_COPY = {"cp", "copy", "copy-item", "install", "rsync", "ln"}           # 마지막 낱말이 받는 쪽
_WRITE = {"tee", "truncate", "set-content", "add-content", "out-file", "clear-content"}
_IN_PLACE = re.compile(r"-(?:[0-9nErsuzplae]*i|-in-place)")             # sed · perl 이 파일을 그 자리에서 고치는 옵션

_CD = {"cd", "pushd", "popd", "chdir", "set-location"}
_DECLARE = {"export", "local", "readonly", "declare"}
_NAME = re.compile(r"\$(?:\{(\w+)\}|(\w+))")
_ROOTED = re.compile(r"[A-Za-z]:|[/~$]")

_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?\s*(['\"]?)([A-Za-z_]\w*)\1")
_SUM = re.compile(r"\(\(.*?\)\)")                                       # `$((1<<N))` 의 `<<` 는 붙임글이 아니다
_SHELL = re.compile(r"(?<![\w.-])(?:bash|sh|zsh|dash|ksh|pwsh|powershell|cmd)(?![\w.-])")
_QUOTED = r""""(?:[^"\\]|\\.)*"|'[^']*'"""
# 돌리기(`2>&1` · `> 파일` · `< 파일`). 앞의 갈래는 그 안에 든 `>` 를 돌리기로 읽지 않게 건너뛸 따옴표 조각이다.
_REDIRECT = re.compile(
    rf"\\.|{_QUOTED}|(?:(?<!\S)\d+|&)?(?P<op><{{1,3}}|<?>{{1,2}})-?(?:&[\d-]+|&?\s*(?P<to>(?:\\.|{_QUOTED}|[^\s;|&<>()\"'\\])+))",
    re.S)


# ---------------------------------------------------------------- 셸 글 펴기

def simple_commands(command: str, cwd: str = "", names: dict[str, str] | None = None,
                    depth: int = 0) -> Iterator[tuple[list[str], list[str], str]]:
    """셸 글을 실제로 도는 홑 명령으로 펴서 (낱말들, `>` 로 쓰는 파일들, 그때의 폴더)를 도는 차례대로 낸다.

    낱말은 따옴표와 돌리기를 떼고 `$이름` 을 앞에서 정한 값으로 바꾼 것이다. `if` · `time` · `X=1` 같은 앞말은 벗기고,
    `$( )` · `( )` · `bash -c "…"` 안도 편다. 붙임글 본문은 셸에 먹이는 것만 본다.
    """
    if depth > MAX_DEPTH:
        return
    names, before = dict(names or {}), cwd
    outside: list[tuple[str, dict[str, str]]] = []  # 열린 괄호마다 들어올 때의 폴더와 이름들
    for segment in split_segments(_without_heredocs(command.replace("\r\n", "\n").replace(">|", ">"))):
        text, inners = extract_substitutions(segment)
        for inner in inners:
            yield from simple_commands(inner, cwd, names, depth + 1)
        text, outs = _without_redirects(text)
        opened = text.count("(") - text.count(")")
        outside += [(cwd, dict(names))] * opened
        tokens = shape_tokens(tokenize(strip_shell_grouping(text.strip()) or text))
        tokens = reduce_wrappers(tokens) or tokens
        words = [_fill(strip_quotes(token), names) for token in tokens]
        yield words, [_fill(out, names) for out in outs], cwd
        if inner := shell_c_payload(tokens):
            yield from simple_commands(inner, cwd, names, depth + 1)
        if command_name(words) in _CD:
            to = next((w for w in words[1:] if w == "-" or not w.startswith("-")), "-")
            cwd, before = (before, cwd) if to == "-" else (_path(to, cwd), cwd)
        _remember(words, names)
        if opened < 0 and outside:
            cwd, names = outside[opened:][0]
            del outside[opened:]


def _without_heredocs(command: str) -> str:
    """붙임글 본문을 뺀다. 셸에 먹이는 본문과, 닫는 줄이 없어 붙임글인지 알 수 없는 것은 남긴다."""
    lines, kept, at = command.split("\n"), [], 0
    while at < len(lines):
        line = lines[at]
        kept.append(line)
        at += 1
        for mark in _HEREDOC.finditer(_SUM.sub("", line)) if not _SHELL.search(line) else ():
            at = next((i + 1 for i in range(at, len(lines)) if lines[i].strip() == mark[2]), at)
    return "\n".join(kept)


def _without_redirects(text: str) -> tuple[str, list[str]]:
    """돌리기를 뺀 글과, 그 가운데 쓰는 파일들."""
    outs: list[str] = []

    def drop(found: re.Match[str]) -> str:
        if not found["op"]:
            return found[0]
        if ">" in found["op"] and found["to"]:
            outs.append(strip_quotes(tokenize(found["to"])[0]))
        return " "

    return _REDIRECT.sub(drop, text), outs


def _fill(word: str, names: dict[str, str]) -> str:
    return _NAME.sub(lambda m: names.get(m[1] or m[2], m[0]), word)


def _remember(words: list[str], names: dict[str, str]) -> None:
    """`이름=값` · `export 이름=값` · `for 이름 in 값 …` 이 정한 값을 적어 둔다. `for` 는 첫 값만 본다."""
    if words[:1] == ["for"] and words[2:3] == ["in"] and len(words) > 3:
        names[words[1]] = words[3]
    for word in words:
        if ENV_ASSIGN_RE.match(word):
            name, _, value = word.partition("=")
            names[name] = value
        elif word not in _DECLARE:
            break


# ---------------------------------------------------------------- 장부 규칙

def classify_order_ledger(command: str, cwd: str | None = None) -> tuple[str, str]:
    """말씀 장부를 고치거나 지우는 명령이면 ("deny", 까닭), 아니면 ("allow", "")."""
    if "harness" not in f"{command} {cwd or ''}".lower():
        return "allow", ""
    for words, outs, here in simple_commands(command, cwd or ""):
        removed, written = _touched(words)
        gone = [_path(word, here) for word in removed]
        if any(_INSIDE in path for path in [*gone, *(_path(word, here) for word in [*written, *outs])]):
            return "deny", LABEL
        if any(path.endswith(_ABOVE) for path in gone):
            return "deny", LABEL
    return "allow", ""


def _touched(words: list[str]) -> tuple[list[str], list[str]]:
    """홑 명령이 (지우거나 옮기는 것들, 쓰는 것들). 읽기만 하는 명령이면 빈 목록 둘."""
    name, rest = command_name(words), [w for w in words[1:] if not w.startswith("-")]
    if name in _REMOVE:
        return rest, []
    if name in _MOVE:
        return rest[:-1], rest[-1:]
    if name in _COPY:
        return [], rest[-1:]
    if name in _WRITE or (name in ("sed", "perl") and any(_IN_PLACE.match(w) for w in words[1:])):
        return [], rest
    if name == "dd":
        return [], [w[3:] for w in rest if w.startswith("of=")]
    if name == "find" and "-delete" in words:
        return rest, []
    if name == "find" and "-exec" in words:  # 뒤 명령이 찾은 것들을 받는다
        at = words.index("-exec")
        return _touched([*words[at + 1:at + 2], *words[1:at], *(w for w in words[at + 2:] if w not in ("{}", ";", r"\;", "+"))])
    return [], []


def _path(word: str, here: str) -> str:
    """견줄 수 있는 경로로. 빗금을 맞추고, 상대 경로는 `here` 에 붙이고, `..` 을 풀고, 끝의 `/*` 를 뗀다."""
    path = (word if _ROOTED.match(word) else f"{here}/{word}").replace("\\", "/").replace("{", "")  # `{_sessions,_log}` 도 잡는다
    return re.sub(r"(?:/[*.]+)+$", "", posixpath.normpath(path)).lower()
