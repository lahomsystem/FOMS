"""알람 계산 결과를 담는 그릇과, 알람이 아직 열려 있는지 보는 판정."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from foms.areas.production_base.schemas.floor_alarm_reads import Alarm


@dataclass
class Plan:
    """사건 하나의 결과 — 만들 알람과 닫을 알람(``(알림 줄, 받는 사람 상태)``)."""

    alarms: list[Alarm] = field(default_factory=list)
    close: list[tuple[Any, Any]] = field(default_factory=list)


def is_open(state: Any) -> bool:
    """아직 누르지 않았고 보관하지도 않은 알람인지."""
    return state.ack_at is None and state.archived_at is None
