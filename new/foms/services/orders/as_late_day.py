"""시공이 끝난 뒤 AS 로 다시 가는 날 — 사무실이 AS 방문일 대신 시공일(품목 시공일)로 잡은 집(운영 #6187).

그날 일정 줄은 시공 줄이라 폰 시공 탭에 '시공완료' 카드로 뜨고, 기사님이 AS 를 끝내거나 다시 접수할 단추가
하나도 없었다(사장님 2026-12-22). 카드 값만 보고 "이날은 AS 하러 가는 날"인지 가린다. 쿼리 없음.

출고 · 생산 · 시공 태블릿도 같은 날을 AS 로 센다(운영 #6033 — 설치를 못 하고 AS 로 다시 나가는 집, 사장님 2026-12-23
"AS로 세고 자수는 빼기"). 줄 종류를 정하기 전에 :func:`split_late_as_days` 로 그날을 시공일에서 AS 방문일로 옮긴다.
"""
from __future__ import annotations

from typing import Any, Iterable

from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.as_cycle_status import (
    AS_COMPLETED,
    AS_IN_PROGRESS,
    AS_RECEIVED,
    current_cycle,
    cycle_status,
)
from foms.services.orders.remake_state import schedule_rows as remake_schedule_rows
from foms.services.orders.schedule_row_kind import (
    MAIN_FLOW_OPEN_STAGE_CODES,
    has_main_installers,
    is_as_status,
    is_main_flow_open,
)

__all__ = ["is_as_day_after_construction", "split_late_as_days"]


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


def split_late_as_days(order: Any, cons_days: Iterable[str], visit_days: Iterable[str],
                       stages: tuple[str, ...] = MAIN_FLOW_OPEN_STAGE_CODES) -> tuple[set[str], set[str]]:
    """시공일 가운데 시공을 마친 뒤 AS 로 다시 가는 날을 AS 방문일로 옮긴 ``(시공일, AS 방문일)``.

    날짜로 줄 종류를 가르는 주문(AS 상태 · 본 흐름 닫힘 · 본 시공자 칸 있음)만 본다. 본 흐름이 열린 주문은 그날 시공이
    남아 있으므로 그대로 둔다. 재시공 재방문 날은 재방문 줄이 맡아 옮기지 않는다. ``structured_data`` 만 읽는다(쿼리 0).

    Args:
        order: ``status`` · ``erp_stage_code`` · ``structured_data`` 를 가진 주문.
        cons_days: 그 화면이 보는 시공일(``YYYY-MM-DD``).
        visit_days: 그 화면이 보는 AS 방문일.
        stages: "본 흐름 열림"으로 볼 단계(출고 화면은 ``SHIPMENT_OPEN_STAGE_CODES``).
    """
    cons, visits = set(cons_days), set(visit_days)
    if not cons or not is_as_status(order) or is_main_flow_open(order, stages) or not has_main_installers(order):
        return cons, visits
    sd = getattr(order, "structured_data", None)
    late = {day for day in cons if is_as_day_after_construction(sd, day)}
    if late:
        late -= {day for _kind, day in remake_schedule_rows(sd)}
    return cons - late, visits | late
