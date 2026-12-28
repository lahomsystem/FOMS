"""만들 알람 하나의 꼴과, 앞서 나간 알람을 되돌아보는 시간."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional

#: 앞 알람을 읽는 시간. 다시 받기와 같은 72시간이라야 안 누른 알람을 빠짐없이 닫는다.
RECENT_HOURS = 72
SENT_HOURS = 24


@dataclass(frozen=True)
class Alarm:
    """만들 알람 하나 — 받는 사람 · 종류 · 글. ``render`` 가 있으면 60초 안의 앞 알람과 합치고, 번호를 넣어 글을 다시 짓는다."""

    user_id: int
    ntype: str
    title: str
    message: str
    numbers: tuple[int, ...] = ()
    render: Optional[Callable[[tuple[int, ...]], tuple[str, str]]] = field(default=None, compare=False)
    #: 공장 전체로 넓혀 받는 사람(작업 · 완료 · 반장이 아닌 생산팀)인지. 태블릿에서만 울리고 폰 알림은 보내지 않는다.
    quiet: bool = False
