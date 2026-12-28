"""느리게 열린 화면이 무엇을 기다렸는지 적은 묶음을 거른다."""

from __future__ import annotations

import re
from typing import Any

_NAV_KEYS: frozenset[str] = frozenset({"dns", "conn", "ttfb", "resp", "dcl", "redir"})
_SLOW_KEYS: frozenset[str] = frozenset({"h", "p", "d", "s", "c", "k"})
_MAX_SLOW_ENTRIES: int = 3
_MAX_HOST_LEN: int = 253
_MAX_STATIC_PATH_LEN: int = 200
_HOST_RE = re.compile(r"^[A-Za-z0-9.-]+$")
_EXT_RE = re.compile(r"^\.[A-Za-z0-9]{1,8}$")
_KIND_RE = re.compile(r"^[a-z]{1,8}$")
#: 받아 주는 가장 긴 시간(ms).
MAX_VALUE_MS: float = 120000.0


def _ms_int(value: Any) -> int | None:
    """0 이상이고 정해진 시간을 넘지 않는 정수만 돌려준다. 참 · 거짓과 소수는 받지 않는다."""
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if 0 <= value <= MAX_VALUE_MS else None


def validate_nav(nav: Any) -> dict[str, int] | None:
    """화면을 여는 단계마다 걸린 시간. 여섯 단계가 모두 있어야 한다."""
    if not isinstance(nav, dict) or set(nav) != _NAV_KEYS:
        return None
    out: dict[str, int] = {}
    for key in sorted(_NAV_KEYS):
        ms = _ms_int(nav[key])
        if ms is None:
            return None
        out[key] = ms
    return out


def _valid_slow_path(p: Any) -> bool:
    """``/static/`` 아래의 주소나 확장자만 받는다. 사진 주소와 서명이 로그에 남지 않게 한다."""
    if not isinstance(p, str):
        return False
    if _EXT_RE.match(p):
        return True
    return (
        p.startswith("/static/")
        and len(p) <= _MAX_STATIC_PATH_LEN
        and "?" not in p
        and "#" not in p
        and all(0x20 < ord(ch) < 0x7F for ch in p)
    )


def validate_slow(slow: Any) -> list[dict[str, Any]] | None:
    """가장 오래 걸린 파일 셋까지의 기록."""
    if not isinstance(slow, list) or len(slow) > _MAX_SLOW_ENTRIES:
        return None
    out: list[dict[str, Any]] = []
    for item in slow:
        if not isinstance(item, dict) or set(item) != _SLOW_KEYS:
            return None
        host, path, kind = item["h"], item["p"], item["k"]
        if not isinstance(host, str) or not host or len(host) > _MAX_HOST_LEN or not _HOST_RE.match(host):
            return None
        if not _valid_slow_path(path):
            return None
        if not isinstance(kind, str) or not _KIND_RE.match(kind):
            return None
        duration, start = _ms_int(item["d"]), _ms_int(item["s"])
        cached = item["c"]
        if duration is None or start is None or isinstance(cached, bool) or cached not in (0, 1):
            return None
        out.append({"h": host, "p": path, "d": duration, "s": start, "c": cached, "k": kind})
    return out
