"""작업장 알람의 종류 이름과, 이미 적힌 알람 글에서 종류 · 도면 번호를 읽는 함수."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.schemas.floor_alarm_text import (
    _MERGE_TAIL,
    _MERGE_TAIL_EN,
    _NUMBER_EN_RE,
    _NUMBER_RE,
    PREFIX,
)

NEW_GIVEN = PREFIX + "NEW_GIVEN"
STOP_TAKEN = PREFIX + "STOP_TAKEN"
STOP_DRAWING = PREFIX + "STOP_DRAWING"
STOP_REVISING = PREFIX + "STOP_REVISING"
STOP_HOLD = PREFIX + "STOP_HOLD"
STOP_CANCELLED = PREFIX + "STOP_CANCELLED"
STOP_FACTORY = PREFIX + "STOP_FACTORY"

#: 시공일이 당겨졌다는 전체 화면 알람. 예전 이름(``NOTICE_DATE``)으로 쌓인 줄도 있다.
STOP_DATE = PREFIX + "STOP_DATE"

URGENT_TYPES: tuple[str, ...] = (NEW_GIVEN, STOP_TAKEN, STOP_DRAWING, STOP_REVISING, STOP_HOLD, STOP_CANCELLED, STOP_FACTORY,
                                 STOP_DATE)


def is_urgent_type(ntype: Any) -> bool:
    """전체 화면으로 띄우는 알람(새 일 · 멈춤)인지. 띠로 뜨는 알람과 다른 종류는 False."""
    return str(ntype or "") in URGENT_TYPES


def numbers_in(message: Any) -> tuple[int, ...]:
    """알람 본문 첫 줄에 적힌 도면 번호. 알림 표에 번호 칸이 없어, 합칠 때 앞 알람의 번호를 글에서 읽는다."""
    first = str(message or "").split("\n", 1)[0]
    found = {int(n) for n in _NUMBER_RE.findall(first)}
    found.update(int(n) for group in _NUMBER_EN_RE.findall(first) for n in group.split(" · "))  # 영어 줄("Drawing 1 · 2")
    return tuple(sorted(found))


def merge_head(title: Any) -> str:
    """합칠 알람을 찾는 열쇠 — 제목에서 "— 도면 n장"(영어는 "— n drawings") 꼬리를 뗀 앞머리.

    앞머리는 언어마다 달라서, 그사이 받는 사람이 언어를 바꾸면 합치지 않고 새 줄이 된다.
    """
    return _MERGE_TAIL_EN.sub("", str(title or "").split(_MERGE_TAIL, 1)[0])
