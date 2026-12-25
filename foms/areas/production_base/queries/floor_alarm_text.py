"""floor_alarm_text.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.schemas.floor_alarm_text import (
    PREFIX,
    _MERGE_TAIL,
    _MERGE_TAIL_EN,
    _NUMBER_EN_RE,
    _NUMBER_RE,
)

NEW_GIVEN = PREFIX + "NEW_GIVEN"
STOP_TAKEN = PREFIX + "STOP_TAKEN"
STOP_DRAWING = PREFIX + "STOP_DRAWING"
STOP_REVISING = PREFIX + "STOP_REVISING"
STOP_HOLD = PREFIX + "STOP_HOLD"
STOP_CANCELLED = PREFIX + "STOP_CANCELLED"
STOP_FACTORY = PREFIX + "STOP_FACTORY"

#: 시공일 당겨짐(#12) 전체 화면 — 2026-12-09 사장님 결정으로 띠(``NOTICE_DATE``)에서 올림. 옛 띠 이름은 이미 쌓인 줄 때문에 남긴다.
STOP_DATE = PREFIX + "STOP_DATE"

URGENT_TYPES: tuple[str, ...] = (NEW_GIVEN, STOP_TAKEN, STOP_DRAWING, STOP_REVISING, STOP_HOLD, STOP_CANCELLED, STOP_FACTORY,
                                 STOP_DATE)


def is_urgent_type(ntype: Any) -> bool:
    """전체 화면 등급(새 일 · 멈춤)인지 — 띠 · 다른 종류는 False."""
    return str(ntype or "") in URGENT_TYPES


def numbers_in(message: Any) -> tuple[int, ...]:
    """알람 본문 첫 줄에 적힌 도면 번호(합칠 때 앞 알람의 번호를 읽는다 — 알림 표에 칸이 없다)."""
    first = str(message or "").split("\n", 1)[0]
    found = {int(n) for n in _NUMBER_RE.findall(first)}
    found.update(int(n) for group in _NUMBER_EN_RE.findall(first) for n in group.split(" · "))  # 영어 줄("Drawing 1 · 2")
    return tuple(sorted(found))


def merge_head(title: Any) -> str:
    """합치기 열쇠 — 제목에서 "— 도면 n장"(영어 줄은 "— n drawings") 꼬리를 뗀 앞머리. 두 말의 앞머리는 서로 같을 수 없어
    합쳐지는 사이에 받는 사람이 언어를 바꾸면 합치지 않고 새 줄이 된다(설계서 §4-3)."""
    return _MERGE_TAIL_EN.sub("", str(title or "").split(_MERGE_TAIL, 1)[0])
