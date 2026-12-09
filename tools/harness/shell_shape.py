"""셸 명령의 겉모양 읽기 — 안전장치(guard_policy)가 명령을 토막 내고 겉옷을 벗기는 부분.

설계서 2026-12-09 F1. 명령을 판정하기 전에 다음을 한다.
  - 토막 나누기: `;` · 줄바꿈 · `&&` · `||` · `|` · `|&` · 홀로 선 `&` · 홀로 선 `{` `}` 에서 자른다.
    따옴표 · `$( )` · 백틱 · `<( )` 안은 한 덩어리로 보고 자르지 않는다.
  - 명령 안의 명령 꺼내기: `$( )` · 백틱 · `<( )` · `>( )` 안의 글을 따로 뽑아 낸다(따옴표 안 `"$( )"` 포함).
  - 겉옷 벗기기: 앞말(`time` · `command` · `exec` · `nice` 등), 제어 낱말(`if` · `then` · `do` · `!` 등),
    `eval` · `cmd /c`, 맨 앞 리다이렉션.
모두 글자만 본다. 저장소 · 세션 정보는 모른다 — 판정은 guard_policy 가 한다.
"""
from __future__ import annotations

import re
import shlex
from functools import lru_cache

#: 선행 환경변수 할당 토큰(`KEY=VAL`) 패턴.
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

#: timeout 지속시간 인자(`60`, `1.5s`, `2m`, `1h` 등) 패턴.
DURATION_RE = re.compile(r"^\d+(?:\.\d+)?[smhd]?$", re.IGNORECASE)

#: 다음 토큰(들)을 그대로 실행하는 단순 래퍼 — 실제 명령까지 토큰을 전진시킨다.
SIMPLE_WRAPPERS: frozenset[str] = frozenset({"nohup", "xargs"})

#: `uv run …` 처럼 뒤 명령을 실행하는 패키지 관리자 래퍼(하위 명령 run).
RUN_WRAPPERS: frozenset[str] = frozenset({"uv", "pipenv", "poetry"})

#: 뒤 명령을 그대로 실행하는 앞말 → 그 앞말이 값을 따로 받는 옵션.
PREFIX_WORDS: dict[str, frozenset[str]] = {
    "time": frozenset({"-f", "--format", "-o", "--output"}),
    "command": frozenset(),
    "builtin": frozenset(),
    "exec": frozenset({"-a"}),
    "nice": frozenset({"-n", "--adjustment"}),
    "ionice": frozenset({"-c", "-n", "-p", "--class", "--classdata"}),
    "stdbuf": frozenset({"-i", "-o", "-e"}),
    "winpty": frozenset(),
    "setsid": frozenset(),
}

#: 명령 맨 앞에 붙어 다음 낱말부터가 진짜 명령인 제어 낱말(셸 문법 · PowerShell 블록).
CONTROL_WORDS: frozenset[str] = frozenset(
    {"if", "then", "elif", "else", "do", "while", "until", "!", "{", "}", "fi", "done", "esac"}
)

#: 토큰 하나로 붙은 리다이렉션(`2>&1` · `>&2` · `2>/dev/null` · `&>file`) — 명령 인자가 아니다.
REDIRECT_RE = re.compile(r"^(?:\d*|&)>>?(?:&\d+-?|[^>&<\s].*)$")

#: 앞에 `\` 가 붙으면 글자 그대로인 낱말(윈도 경로 `C:\dir` 의 `\d` 는 건드리지 않는다).
_ESCAPABLE = "$`;&|<>(){}'\"\\"

#: 큰따옴표 안에서 `\` 가 뒤 글자를 글자 그대로 만드는 것들.
_DQ_ESCAPES = "$`\"\\"

_PLACEHOLDER = "$SUBST"


# ---------------------------------------------------------------------------
# 토큰
# ---------------------------------------------------------------------------

def tokenize(segment: str) -> list[str]:
    """세그먼트를 argv 토큰으로 분해한다 (Windows 경로 보존 위해 posix=False).

    posix=False 는 백슬래시를 이스케이프로 취급하지 않아 `C:\\path` 가 보존된다.
    파싱 실패(따옴표 불균형 등) 시 단순 공백 분해로 폴백한다.
    """
    try:
        return shlex.split(segment, posix=False)
    except ValueError:
        return segment.split()


def strip_quotes(token: str) -> str:
    """토큰을 감싼 짝맞는 따옴표 한 겹을 제거한다."""
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
        return token[1:-1]
    return token


def command_name(tokens: list[str]) -> str:
    """첫 토큰에서 실행 파일 이름(경로/확장자 제거, 소문자)을 추출한다."""
    if not tokens:
        return ""
    first = strip_quotes(tokens[0]).replace("\\", "/")
    base = first.rsplit("/", 1)[-1]
    if base.lower().endswith(".exe"):
        base = base[:-4]
    return base.lower()


# ---------------------------------------------------------------------------
# 덩어리 찾기 — 따옴표 · $( ) · 백틱 · <( ) · >( )
# ---------------------------------------------------------------------------

@lru_cache(maxsize=65536)
def region_end(text: str, i: int) -> int | None:
    """`text[i]` 에서 시작하는 따옴표 · 명령 치환 덩어리의 끝(그 다음 위치). 덩어리가 아니면 None.

    같은 (글, 자리)를 거듭 풀면 짝 없는 `$(` 가 늘수록 지수 시간이 되므로 결과를 기억해 둔다.
    """
    ch = text[i]
    if ch == "'":
        j = text.find("'", i + 1)
        return j + 1 if j >= 0 else None
    if ch == '"':
        return _dq_end(text, i)
    if ch == "`":
        return _backtick_end(text, i)
    if ch in "$<>" and text.startswith("(", i + 1):
        return _paren_end(text, i + 1)
    return None


def _dq_end(text: str, i: int) -> int | None:
    """큰따옴표 덩어리 끝. 안의 `$( )` · 백틱은 한 덩어리로 건너뛴다(`\\$` · `\\"` · `\\\\` 같은 이스케이프는 글자)."""
    j, n = i + 1, len(text)
    while j < n:
        ch = text[j]
        if ch == "\\" and j + 1 < n and text[j + 1] in _DQ_ESCAPES:
            j += 2
            continue
        if ch == '"':
            return j + 1
        end = region_end(text, j) if ch in "$`" else None
        j = end if end else j + 1
    return None


def _backtick_end(text: str, i: int) -> int | None:
    j, n = i + 1, len(text)
    while j < n:
        if text[j] == "\\":
            j += 2
            continue
        if text[j] == "`":
            return j + 1
        j += 1
    return None


def _paren_end(text: str, i: int) -> int | None:
    """`text[i] == "("` 짝이 맞는 `)` 다음 위치. 짝이 없으면 None. 안의 따옴표 · 중첩 치환은 건너뛴다."""
    depth, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n and text[i + 1] in _ESCAPABLE:
            i += 2
            continue
        end = region_end(text, i) if ch in "'\"`$<>" else None
        if end:
            i = end
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


# ---------------------------------------------------------------------------
# 토막 나누기
# ---------------------------------------------------------------------------

def _is_standalone_brace(text: str, i: int, buf: list[str]) -> bool:
    """`{` · `}` 가 낱말 하나로 홀로 서 있는지(`stash@{0}` · `{}` · `${x}` 는 아님)."""
    prev = "".join(buf)[-1:]
    if prev and not prev.isspace():
        return False
    nxt = text[i + 1] if i + 1 < len(text) else ""
    if text[i] == "{":
        return nxt == "" or nxt.isspace()
    return nxt == "" or nxt.isspace() or nxt in ";&|)"


def _boundary_len(text: str, i: int, buf: list[str]) -> int:
    """`text[i]` 가 토막 경계면 그 길이, 아니면 0."""
    ch = text[i]
    nxt = text[i + 1] if i + 1 < len(text) else ""
    if ch in ";\n":
        return 1
    if ch == "&":
        if nxt == "&":
            return 2
        prev = buf[-1][-1:] if buf else ""
        return 0 if (prev in (">", "<") or nxt == ">") else 1  # `2>&1` · `&>file` 은 경계가 아니다
    if ch == "|":
        return 2 if nxt in ("|", "&") else 1
    if ch in "{}":
        return 1 if _is_standalone_brace(text, i, buf) else 0
    return 0


def join_line_continuations(text: str) -> str:
    """따옴표 밖 줄 이음(역슬래시 + 줄바꿈)을 공백 하나로 바꾼다. 홑따옴표 안은 셸 규칙대로 그대로 둔다.

    `git push` 뒤 줄 이음에서 자르면 push 인자가 다른 토막으로 떨어져 나간다.
    """
    if "\\\n" not in text:
        return text
    out: list[str] = []
    i, n, in_dq = 0, len(text), False
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            out.append(" " if text[i + 1] == "\n" else text[i:i + 2])
            i += 2
            continue
        if ch == "'" and not in_dq:
            j = text.find("'", i + 1)
            stop = j + 1 if j >= 0 else i + 1  # 짝 없는 홑따옴표는 글자로 본다
            out.append(text[i:stop])
            i = stop
            continue
        in_dq = in_dq != (ch == '"')
        out.append(ch)
        i += 1
    return "".join(out)


def split_segments(command: str) -> list[str]:
    """복합 셸 명령을 경계(`;` · 줄바꿈 · `&&` · `||` · `|` · `|&` · 홀로 선 `&` `{` `}`)로 분해한다.

    따옴표 · `$( )` · 백틱 · `<( )` 덩어리 안은 자르지 않는다.

    파라미터:
        command: 원본 명령 문자열(호출자가 `\\r\\n`/`\\r`→`\\n` 정규화 후 전달).
    반환: 공백 정리된 비어있지 않은 세그먼트 리스트.
    """
    command = join_line_continuations(command)
    segments: list[str] = []
    buf: list[str] = []
    i, n = 0, len(command)
    while i < n:
        ch = command[i]
        if ch == "\\" and i + 1 < n and command[i + 1] in _ESCAPABLE:
            buf.append(command[i:i + 2])
            i += 2
            continue
        end = region_end(command, i) if ch in "'\"`$<>" else None
        if end:
            buf.append(command[i:end])
            i = end
            continue
        step = _boundary_len(command, i, buf)
        if step:
            segments.append("".join(buf))
            buf = []
            i += step
            continue
        buf.append(ch)
        i += 1
    segments.append("".join(buf))
    return [s.strip() for s in segments if s.strip()]


# ---------------------------------------------------------------------------
# 명령 안의 명령 꺼내기
# ---------------------------------------------------------------------------

def _substitution_span(text: str, i: int, in_dq: bool) -> tuple[str, int] | None:
    """`text[i]` 가 `$( )` · 백틱 · `<( )` · `>( )` 의 시작이면 (안쪽 글, 끝 위치). `$(( ))` 는 셈식이라 제외."""
    ch = text[i]
    if ch == "`":
        end = _backtick_end(text, i)
        return (text[i + 1:end - 1], end) if end else None
    if ch == "$" and text.startswith("(", i + 1) and not text.startswith("((", i + 1):
        end = _paren_end(text, i + 1)
        return (text[i + 2:end - 1], end) if end else None
    if ch in "<>" and not in_dq and text.startswith("(", i + 1):
        end = _paren_end(text, i + 1)
        return (text[i + 2:end - 1], end) if end else None
    return None


def extract_substitutions(text: str) -> tuple[str, list[str]]:
    """세그먼트 안의 명령 치환을 `$SUBST` 로 바꾸고 안쪽 글을 따로 돌려준다.

    작은따옴표 안 · `\\$(` · `$((` 셈식은 건드리지 않는다. 큰따옴표 안의 `$( )` · 백틱은 뽑는다.
    `$SUBST` 는 effective_repo 의 "풀 수 없는 경로" 표지(`$`)를 그대로 살린다.
    """
    out: list[str] = []
    inners: list[str] = []
    i, n, in_dq = 0, len(text), False
    while i < n:
        ch = text[i]
        nxt = text[i + 1:i + 2]
        if ch == "\\" and i + 1 < n and nxt in (_DQ_ESCAPES if in_dq else _ESCAPABLE):
            out.append(text[i:i + 2])
            i += 2
            continue
        if ch == "'" and not in_dq:
            end = region_end(text, i)
            if end:
                out.append(text[i:end])
                i = end
                continue
        if ch == '"':
            in_dq = not in_dq
        span = _substitution_span(text, i, in_dq)
        if span:
            inners.append(span[0])
            out.append(_PLACEHOLDER)
            i = span[1]
            continue
        out.append(ch)
        i += 1
    return "".join(out), inners


# ---------------------------------------------------------------------------
# 겉옷 벗기기
# ---------------------------------------------------------------------------

def shape_tokens(tokens: list[str]) -> list[str]:
    """토큰 하나짜리 리다이렉션과 맨 앞 제어 낱말(`if` `then` `do` `!` …)을 벗긴다.

    바뀐 것이 없으면 받은 리스트를 그대로 돌려준다(호출부가 원문을 유지하도록).
    """
    kept = [t for t in tokens if not REDIRECT_RE.match(t)]
    i = 0
    while i < len(kept) and kept[i] in CONTROL_WORDS:
        i += 1
    return kept[i:] if (i or len(kept) != len(tokens)) else tokens


def strip_shell_grouping(segment: str) -> str | None:
    """서브셸 `(...)`·명령치환 `$(...)`·백틱 그룹 문자를 세그먼트 선두/말미에서 제거한다.

    제거가 발생하면 내부 명령 문자열을, 아니면 None 을 반환한다. 그룹 안의
    위험 명령(`(git push --force origin production)` 등)이 첫 토큰 디스패치를
    우회하지 못하도록 재귀 판정 대상으로 되돌린다.
    """
    inner = segment
    changed = False
    while inner.startswith("$("):
        inner, changed = inner[2:], True
    while inner and inner[0] in "(`":
        inner, changed = inner[1:], True
    while inner and inner[-1] in ")`":
        inner, changed = inner[:-1], True
    inner = inner.strip()
    return inner if (changed and inner) else None


def _skip_env_opts(tokens: list[str], i: int) -> int:
    """`env` 의 옵션(`-i`, `-u NAME` 등)을 건너뛴 다음 토큰 인덱스를 반환한다."""
    n = len(tokens)
    while i < n:
        tok = strip_quotes(tokens[i]).lower()
        if tok in ("-u", "--unset"):
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        break
    return i


def _skip_timeout_opts(tokens: list[str], i: int) -> int:
    """`timeout` 의 옵션(`-s SIG`, `-k DUR`, `--preserve-status`)과 지속시간 인자를 건너뛴다."""
    n = len(tokens)
    while i < n:
        tok = strip_quotes(tokens[i]).lower()
        if tok in ("-s", "--signal", "-k", "--kill-after"):
            i += 2
            continue
        if tok.startswith("-"):
            i += 1
            continue
        if DURATION_RE.match(tok):
            i += 1
            continue
        break
    return i


def _skip_prefix_opts(tokens: list[str], i: int, value_opts: frozenset[str]) -> int:
    """앞말(`time` · `nice` 등)의 옵션을 건너뛴다. `value_opts` 는 값을 하나 더 먹는 옵션."""
    n = len(tokens)
    while i < n:
        tok = strip_quotes(tokens[i]).lower()
        if tok in value_opts:
            i += 2
        elif tok.startswith("-"):
            i += 1
        else:
            break
    return i


def reduce_wrappers(tokens_raw: list[str]) -> list[str] | None:
    """선행 `KEY=VAL` 할당과 실행 래퍼(`env`/`nohup`/`timeout`/`xargs`/앞말)를 벗긴다.

    벗겨낸 뒤 남은 '실제 실행 명령' 토큰 리스트를 반환한다. 벗길 래핑이
    없으면(일반 명령) None 을 반환해 호출자가 정상 디스패치하도록 한다.
    """
    i, n, changed = 0, len(tokens_raw), False
    while i < n:
        tok = strip_quotes(tokens_raw[i])
        if ENV_ASSIGN_RE.match(tok):
            i, changed = i + 1, True
            continue
        name = command_name([tokens_raw[i]])
        if name == "env":
            i, changed = _skip_env_opts(tokens_raw, i + 1), True
            continue
        if name == "timeout":
            i, changed = _skip_timeout_opts(tokens_raw, i + 1), True
            continue
        if name in PREFIX_WORDS:
            i, changed = _skip_prefix_opts(tokens_raw, i + 1, PREFIX_WORDS[name]), True
            continue
        if name in SIMPLE_WRAPPERS:
            i, changed = i + 1, True
            continue
        if (name in RUN_WRAPPERS and i + 1 < n
                and strip_quotes(tokens_raw[i + 1]).lower() == "run"):
            i, changed = i + 2, True
            while i < n and strip_quotes(tokens_raw[i]).startswith("-"):
                i += 1
            if i < n and strip_quotes(tokens_raw[i]).lower().endswith(".py"):
                return ["python", *tokens_raw[i:]]  # `uv run x.py` 는 python 실행
            continue
        break
    if changed and 0 < i < n:
        return tokens_raw[i:]
    return None


def clean_word(token: str) -> str:
    """낱말에서 따옴표를 벗기고(`prod''uction` → `production`) 따옴표 밖 리다이렉션(`>/dev/null`)을 뗀다."""
    out: list[str] = []
    quote = ""
    for ch in token:
        if quote:
            if ch == quote:
                quote = ""
            else:
                out.append(ch)
        elif ch in "'\"":
            quote = ch
        elif ch in "<>":
            break
        else:
            out.append(ch)
    return "".join(out)
