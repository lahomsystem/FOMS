"""하위 셸에 명령 글을 넘기는 꼴(`bash -c` · `powershell -Command` · `eval` · `cmd /c`)에서 그 글을 꺼낸다.

설계서 2026-12-09 F1. shell_shape 에서 갈라 낸 모듈 — 글자만 본다. 판정은 guard_policy 가 한다.
"""
from __future__ import annotations

import re

from shell_shape import command_name, strip_quotes

#: powershell 계열 인터프리터 이름.
_PWSH_NAMES: tuple[str, ...] = ("pwsh", "powershell")

#: `-c`/`-lc`/`-Command` 뒤 문자열을 하위 셸로 실행하는 인터프리터.
SHELL_INTERPRETERS: frozenset[str] = frozenset(
    {"bash", "sh", "zsh", "dash", "ash", "ksh", *_PWSH_NAMES}
)

#: 인터프리터의 "다음 인자를 명령 문자열로 실행" 플래그(소문자 비교).
SHELL_C_FLAGS: frozenset[str] = frozenset({"-c", "-lc", "-lic", "-ic", "-command"})

#: `cmd /c <명령>` 의 플래그(소문자 비교, git bash 의 `//c` 포함).
CMD_FLAGS: frozenset[str] = frozenset({"/c", "//c", "/k", "//k"})


def _payload_text(rest: list[str]) -> str | None:
    """`eval` · `cmd /c` 뒤 낱말들을 명령 글 하나로 합친다(낱말 하나면 따옴표 한 겹 벗김)."""
    if not rest:
        return None
    return strip_quotes(rest[0]) if len(rest) == 1 else " ".join(rest)


#: bash 계열이 값을 하나 더 먹는 옵션.
_POSIX_VALUE_OPTS: frozenset[str] = frozenset({"-o", "+o", "-O", "+O", "--rcfile", "--init-file"})

#: powershell · pwsh 의 `-Command` 와 그 줄임말.
_PWSH_COMMAND_FLAGS: frozenset[str] = frozenset({"-c", "-com", "-comm", "-comma", "-comman", "-command"})

#: powershell · pwsh 가 값을 하나 더 먹는 옵션의 전체 이름과 짧은 별칭(앞 두 글자 이상만 맞아도 알아본다).
_PWSH_VALUE_NAMES: tuple[str, ...] = (
    "executionpolicy", "inputformat", "outputformat", "windowstyle", "version",
    "configurationname", "workingdirectory", "settingsfile", "custompipename",
)
_PWSH_VALUE_ALIASES: frozenset[str] = frozenset({"ep", "if", "of", "w", "v"})
_POSIX_C_BUNDLE_RE = re.compile(r"-[A-Za-z]*c[A-Za-z]*")  # `-c` · `-ec` · `-xc` · `-lic` 처럼 묶인 짧은 옵션


def _is_command_flag(shell: str, tok: str) -> bool:
    """`tok` 가 "다음 인자를 명령 글로 실행" 옵션인가."""
    low = tok.lower()
    if low in SHELL_C_FLAGS:
        return True
    if shell in _PWSH_NAMES:
        return low in _PWSH_COMMAND_FLAGS
    return bool(_POSIX_C_BUNDLE_RE.fullmatch(tok))


def _takes_value(shell: str, tok: str) -> bool:
    """`tok` 가 값을 하나 더 먹는 옵션인가(그 값은 명령 글이 아니다)."""
    if shell in _PWSH_NAMES:
        opt = tok.lstrip("-").lower()
        return opt in _PWSH_VALUE_ALIASES or (len(opt) >= 2 and any(n.startswith(opt) for n in _PWSH_VALUE_NAMES))
    return tok in _POSIX_VALUE_OPTS


def shell_c_payload(tokens_raw: list[str]) -> str | None:
    """하위 셸이 실행할 명령 글을 돌려준다.

    `bash|sh|zsh|pwsh|powershell -c/-lc/-ec/-Command "<글>"`, `eval <글>`, `cmd /c <글>` 이 대상이다.
    명령 옵션 앞의 다른 옵션(`-NoProfile` · `-o pipefail` · `-ExecutionPolicy Bypass`)은 건너뛴다.
    스크립트 이름 같은 대시 없는 낱말을 만나면 그 뒤는 열지 않는다. 해당 패턴이 아니거나 글이 없으면 None.
    """
    if not tokens_raw:
        return None
    name = command_name([tokens_raw[0]])
    if name == "eval":
        return _payload_text(tokens_raw[1:])
    if name == "cmd":
        for j in range(1, len(tokens_raw)):
            if strip_quotes(tokens_raw[j]).lower() in CMD_FLAGS:
                return _payload_text(tokens_raw[j + 1:])
        return None
    if name not in SHELL_INTERPRETERS:
        return None
    j = 1
    while j < len(tokens_raw):
        tok = strip_quotes(tokens_raw[j])
        if _is_command_flag(name, tok):
            rest = tokens_raw[j + 1:]
            if name in _PWSH_NAMES:
                return _payload_text(rest)
            return strip_quotes(rest[0]) if rest else None
        if not tok.startswith(("-", "+")):
            return None
        j += 2 if _takes_value(name, tok) else 1
    return None
