"""시공이 끝난 뒤 AS 로 다시 가는 날 — 사무실이 AS 방문일 대신 시공일(품목 시공일)로 잡은 집(운영 #6187).

그날 일정 줄은 시공 줄이라 폰 시공 탭에 '시공완료' 카드로 뜨고, 기사님이 AS 를 끝내거나 다시 접수할 단추가
하나도 없었다(사장님 2026-12-22). 카드 값만 보고 "이날은 AS 하러 가는 날"인지 가린다. 쿼리 없음.
"""
from __future__ import annotations

from typing import Any

from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.as_cycle_service import (
    AS_COMPLETED,
    AS_IN_PROGRESS,
    AS_RECEIVED,
    current_cycle,
    cycle_status,
)

__all__ = ["is_as_day_after_construction"]


def _received_day(cycle: dict) -> str:
    """그 AS 건을 접수한 날(``YYYY-MM-DD``, KST). 읽을 수 없으면 빈 글."""
    day = str(cycle.get("received_date") or "").strip()[:10]
    opened = cycle.get("opened_at")
    return day or (format_datetime_kst(opened, "%Y-%m-%d") if opened else "")


def is_as_day_after_construction(sd: Any, day: str) -> bool:
    """시공을 이미 마친 주문의 그날이 AS 하러 가는 날인가(부르는 쪽이 '시공완료' 카드인지 먼저 본다).

    * 지금 AS 건을 **그날보다 앞서** 접수했어야 한다 — 원래 시공한 날과, 그날 현장에서 새로 접수한 건은 아니다.
    * 그 건이 열려 있거나, 끝났어도 그날 또는 그 뒤에 끝났어야 한다 — 먼저 끝난 AS 는 그날 일이 아니다.
    * AS 방문일이 다른 날로 따로 잡혀 있으면 그날이 AS 가는 날이다.

    Args:
        sd: 주문 ``structured_data``.
        day: 카드의 날(``YYYY-MM-DD``).
    """
    sd = sd if isinstance(sd, dict) else {}
    cycle = current_cycle(sd)
    if not day or cycle is None:
        return False
    visit = (sd.get("schedule") or {}).get("as_visit")
    visit_day = str((visit if isinstance(visit, dict) else {}).get("date") or "").strip()[:10]
    if visit_day and visit_day != day:
        return False
    received = _received_day(cycle)
    if not received or received >= day:
        return False
    status = cycle_status(cycle)
    if status in (AS_RECEIVED, AS_IN_PROGRESS):
        return True
    return status == AS_COMPLETED and str(cycle.get("completed_date") or "")[:10] >= day
