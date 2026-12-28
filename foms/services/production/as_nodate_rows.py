"""생산 첫 화면 날짜 탭 'AS · 날짜 미정' 묶음에 설 주문 고르기(설계서 ``docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md`` 5절 · 시안 ④).

도면팀이 AS 도면을 보냈는데 방문일이 아직 없는 주문은 어느 날짜 장에도 안 서서 공장이 볼 수 없었다. 날짜별 장의 AS 묶음 아래에 따로 세우고,
방문일이 잡히면 그 날짜의 AS 줄로 옮긴다. [AS 생산 완료]를 누른 주문은 누른 그날까지 남겨 잘못 눌렀을 때 [취소]할 수 있게 한다.
줄 만들기는 ``revisit_rows`` 가 AS 줄과 같은 함수로 하고, 여기는 판정만 한다(쿼리 0).
"""
from __future__ import annotations

import datetime
from typing import Any, Collection

from sqlalchemy import and_

from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.as_axis_read import AS_OPEN_VALUES, LEGACY_AS_STATUS_TO_AXIS, open_as_status_text
from foms.services.orders.as_drawing import AS_DRAWING_STATUS_KEY, STATUS_CANCELLED, open_as_cycle_id
from foms.services.orders.as_drawing_sent import SENT_STATUSES, latest_round
from foms.services.production.as_production_done import as_production_state
from foms.services.production.ship_dates import PANE_PAST, pane_key
from foms.services.shipment_dashboard_helpers import (
    extract_all_construction_dates, extract_as_visit_dates, is_sales_delivery_order,
)
from foms.services.shipment_read_model import shipment_kind_days
from models import Order

__all__ = ["NODATE_WORD", "OPEN_STATUSES", "done_and_gone", "is_nodate_as", "nodate_candidate_clause"]

#: 시공일 칸 글(PC · 태블릿 · 폰 같은 글).
NODATE_WORD = "날짜 미정"
OPEN_STATUSES = tuple(s for s, axis in LEGACY_AS_STATUS_TO_AXIS.items() if axis in AS_OPEN_VALUES)
#: 그만둔 차수가 마지막이면 평평한 키는 CANCELLED 지만 그 앞 차수의 도면은 살아 있다 — 읽어 와서 :func:`is_nodate_as` 가 다시 가른다.
_CANDIDATE_DRAWING = (*SENT_STATUSES, STATUS_CANCELLED)


def nodate_candidate_clause() -> Any:
    """후보 주문 SQL 조건 — 열린 AS 상태이고 AS 도면을 보낸 주문. ``revisit_candidates`` 의 한 쿼리에 OR 로 붙는다(쿼리를 더하지 않는다)."""
    return and_(Order.status.in_(OPEN_STATUSES),
                Order.structured_data[AS_DRAWING_STATUS_KEY].as_string().in_(_CANDIDATE_DRAWING))


def _sent_now(sd: dict) -> bool:
    """지금 열린 AS 건의 최신 차수 도면이 공장에 와 있는가. 차수에 AS 건 번호가 없으면(옛 기록) 지금 건의 것으로 본다."""
    rnd = latest_round(sd)
    if not rnd or rnd.get("status") not in SENT_STATUSES:
        return False
    if not any(isinstance(f, dict) and str(f.get("key") or "").strip() for f in rnd.get("files") or []):
        return False
    cycle_id = str(rnd.get("cycle_id") or "").strip()
    return not cycle_id or cycle_id == open_as_cycle_id(sd)


def _has_visit(order: Any, today: datetime.date) -> bool:
    """방문일이 잡혀 이미 다른 장에 서는가 — 지난 7일 안의 방문도 '지난 7일' 장에 서 있어 두 번 세우지 않는다. 그보다 옛 방문만 있으면 False."""
    cons = {str(d)[:10] for d in extract_all_construction_dates(order)}
    _cons, visits = shipment_kind_days(order, cons, {str(d)[:10] for d in extract_as_visit_dates(order)})
    for text in visits:
        try:
            day = datetime.date.fromisoformat(text)
        except ValueError:
            continue
        if pane_key(day, today) != PANE_PAST:
            return True
    return False


def done_and_gone(sd: dict, today: datetime.date) -> bool:
    """[AS 생산 완료]를 누른 날이 지났는가. 누른 그날은 False 라 줄이 '생산 완료 · [취소]'로 남는다. 누른 때가 없으면 True."""
    done = as_production_state(sd)
    return done is not None and format_datetime_kst(done["ts"] or None, "%Y-%m-%d") != today.isoformat()


def is_nodate_as(order: Any, today: datetime.date, as_days: Collection[datetime.date] = ()) -> bool:
    """'AS · 날짜 미정' 묶음에 설 주문인가.

    Args:
        order: 일정 줄을 읽어 둔 주문.
        today: KST 오늘.
        as_days: 이 주문이 이미 AS 줄로 선 날(오늘 · 앞날이 있으면 방문이 잡힌 것이다).

    Returns:
        AS 가 열려 있고, 잡힌 방문일이 없고, 최신 차수 도면을 보냈고, [AS 생산 완료] 전이거나 오늘 누른 것이면 True.
        영업/택배 전달 주문은 AS 줄과 같은 규칙으로 뺀다.
    """
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    if not open_as_status_text(order) or is_sales_delivery_order(order) or not _sent_now(sd):
        return False
    if any(day >= today for day in as_days) or _has_visit(order, today):
        return False
    return not done_and_gone(sd, today)
