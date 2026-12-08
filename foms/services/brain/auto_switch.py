"""'저절로 넣기' 종류별 끔 표시(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` 일 5 · D362).

한 주 다시 확인(:mod:`.auto_recheck`)에서 사람이 '아니요' 한 수가 :data:`WRONG_MAX` 를 넘은 연결 종류는 저절로 넣지 않는다 —
그 종류는 가르기(:func:`.sure.lane_of`)에서 ``auto`` 대신 ``group`` 이 된다.

- **남기는 곳**: 시스템 설정 표(``SystemSetting``) 한 줄 :data:`KEY` — 새 표 · 새 칸이 없다. 값은
  ``{"kinds": {<연결 종류>: {"off": 참/거짓, "at": 바뀐 때(UTC, 글), "wrong": 끌 때 센 '아니요' 수}}}``. 줄이 없으면 모두 켜짐.
- **다시 켜기**(:func:`turn_on`)는 사람이 관리자 스크립트로 한다. 켠 때(``at``) 이후의 '아니요'만 다시 센다(켜자마자 또 꺼지지 않게).
읽기는 :func:`off_kinds` · :func:`since_of`, 쓰기는 :func:`turn_off` · :func:`turn_on`(flush 만 — 커밋은 부르는 쪽).
"""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from models import SystemSetting

__all__ = ["KEY", "WRONG_MAX", "off_kinds", "since_of", "turn_off", "turn_on"]

KEY = "brain_auto_lane"
#: 같은 종류에서 사람이 '아니요' 한 수가 이 수를 넘으면 그 종류의 저절로 넣기를 끈다(D362).
WRONG_MAX = 2
_STAMP = "%Y-%m-%dT%H:%M:%S"


def _kinds(session: Any) -> dict[str, Any]:
    row = session.get(SystemSetting, KEY)
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    kinds = value.get("kinds")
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
    """그 종류 한 칸을 통째로 바꾼다(deepcopy → 고침 → 다시 넣기 → ``flag_modified``)."""
    row = session.get(SystemSetting, KEY, with_for_update=True)
    if row is None:
        session.add(SystemSetting(setting_key=KEY, setting_value={"kinds": {kind: entry}},
                                  description="회사 지식 저절로 넣기 종류별 끔 표시(설계 2026-12-08 일 5)"))
    else:
        value = copy.deepcopy(row.setting_value if isinstance(row.setting_value, dict) else {})
        kinds = value.get("kinds") if isinstance(value.get("kinds"), dict) else {}
        kinds[kind] = entry
        value["kinds"] = kinds
        row.setting_value = value
        flag_modified(row, "setting_value")
        row.version = int(row.version or 1) + 1
    session.flush()


def turn_off(session: Any, kind: str, *, now: datetime.datetime, wrong: int) -> None:
    """그 종류의 저절로 넣기를 끈다(끌 때 센 '아니요' 수도 남긴다)."""
    _put(session, kind, {"off": True, "at": now.strftime(_STAMP), "wrong": int(wrong)})


def turn_on(session: Any, kind: str, *, now: datetime.datetime) -> None:
    """그 종류를 다시 켠다 — 이 때 이후의 '아니요'만 센다."""
    _put(session, kind, {"off": False, "at": now.strftime(_STAMP), "wrong": 0})
