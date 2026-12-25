"""floor_alarm_reads.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from foms.areas.production_base.schemas.floor_alarm_reads import Alarm


@dataclass
class Plan:
    """사건 하나의 결과 — 만들 알람 · 닫을 알람(``(알림 줄, 받는 사람 상태)``)."""

    alarms: list[Alarm] = field(default_factory=list)
    close: list[tuple[Any, Any]] = field(default_factory=list)


def is_open(state: Any) -> bool:
    """안 누르고(``ack_at`` 없음) 보관도 안 된 알람인지."""
    return state.ack_at is None and state.archived_at is None
