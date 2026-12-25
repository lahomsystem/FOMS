"""floor_alarm_reads.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

#: 앞 알람을 읽는 기간(다시 받기와 같은 72시간 — 안 누른 알람을 닫으려면 그만큼 봐야 한다) · "이미 나갔던" 판정 기간 · 합치기 기간.
RECENT_HOURS = 72
SENT_HOURS = 24


@dataclass(frozen=True)
class Alarm:
    """만들 알람 하나 — 받는 사람 · 종류 · 글. ``render`` 가 있으면 60초 합치기 대상(번호를 넣어 글을 다시 짓는다)."""

    user_id: int
    ntype: str
    title: str
    message: str
    numbers: tuple[int, ...] = ()
    render: Optional[Callable[[tuple[int, ...]], tuple[str, str]]] = field(default=None, compare=False)
    #: 공장 전체로 넓혀서 받는 사람(작업 · 완료 · 반장이 아닌 그 공장 생산팀) — 태블릿 화면에서만 울리고 폰 알림은 안 건다(2026-12-10).
    quiet: bool = False
