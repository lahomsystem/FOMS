"""'저절로 넣기' 종류별 끔 표시."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.core.settings import locked_setting, saved_setting, write_setting

__all__ = ["KEY", "WRONG_MAX", "off_kinds", "since_of", "turn_off", "turn_on"]
KEY = "brain_auto_lane"

#: 같은 종류에서 사람이 '아니요' 한 수가 이 수를 넘으면 그 종류의 저절로 넣기를 끈다(D362).
WRONG_MAX = 2
_STAMP = "%Y-%m-%dT%H:%M:%S"


def _kinds(session: Any) -> dict[str, Any]:
    return _kinds_of(saved_setting(session, KEY).value)


def _kinds_of(value: Any) -> dict[str, Any]:
    kinds = value.get("kinds") if isinstance(value, dict) else None
    return kinds if isinstance(kinds, dict) else {}


def off_kinds(session: Any) -> frozenset[str]:
    """지금 꺼진 연결 종류."""
    return frozenset(k for k, v in _kinds(session).items() if isinstance(v, dict) and v.get("off") is True)


def since_of(session: Any, kind: str) -> Optional[datetime.datetime]:
    """그 종류를 마지막으로 켜거나 끈 때(UTC naive) — 없으면 ``None``('아니요'를 처음부터 센다)."""
    stamp = (_kinds(session).get(kind) or {}).get("at") if isinstance(_kinds(session).get(kind), dict) else None
    try:
        return datetime.datetime.strptime(stamp, _STAMP) if isinstance(stamp, str) else None
    except ValueError:
        return None


def _put(session: Any, kind: str, entry: dict[str, Any]) -> None:
    """그 종류 한 칸을 통째로 바꾼다."""
    value = locked_setting(session, KEY).value
    kept = value if isinstance(value, dict) else {}
    write_setting(session, KEY, {**kept, "kinds": {**_kinds_of(value), kind: entry}},
                  description="회사 지식 저절로 넣기 종류별 끔 표시(설계 2026-12-08 일 5)")


def turn_off(session: Any, kind: str, *, now: datetime.datetime, wrong: int) -> None:
    """그 종류의 저절로 넣기를 끈다(끌 때 센 '아니요' 수도 남긴다)."""
    _put(session, kind, {"off": True, "at": now.strftime(_STAMP), "wrong": int(wrong)})


def turn_on(session: Any, kind: str, *, now: datetime.datetime) -> None:
    """그 종류를 다시 켠다 — 이 때 이후의 '아니요'만 센다."""
    _put(session, kind, {"off": False, "at": now.strftime(_STAMP), "wrong": 0})
