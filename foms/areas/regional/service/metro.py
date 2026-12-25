"""수도권 주문판의 칸마다 어떤 주문을 올릴지 정한다."""

from __future__ import annotations

import datetime
from collections.abc import Callable

from sqlalchemy.orm import Session

from foms.areas.regional.queries import metro as queries
from models import Order


def metro_sections(db: Session, search_query: str, today: datetime.date) -> dict[str, list[Order]]:
    """칸 이름마다 올릴 주문을 준다. 알림 칸에 오른 주문은 진행 중 칸에서 뺀다."""
    alerts = {
        "urgent_alerts": [
            order
            for order in queries.load_measured_today_candidates(db, search_query)
            if _has_text_date(order.measurement_date, today.strftime("%Y-%m-%d"))
        ],
        "measurement_alerts": [
            order
            for order in queries.load_unscheduled_candidates(db, search_query)
            if _any_date(order.measurement_date, lambda day: day < today)
        ],
        "pre_measurement_alerts": [
            order
            for order in queries.load_before_measurement_candidates(db, search_query)
            if not order.measurement_date or _any_date(order.measurement_date, lambda day: day > today)
        ],
        "installation_alerts": [
            order
            for order in queries.load_installation_candidates(db, search_query)
            if _any_date(order.scheduled_date, lambda day: day < today)
        ],
    }
    alert_ids = {order.id for orders in alerts.values() for order in orders}
    return {
        **alerts,
        "as_orders": queries.load_as_orders(db, search_query),
        "hold_orders": queries.load_hold_orders(db, search_query),
        "normal_orders": queries.load_normal_orders(db, search_query, alert_ids),
        "completed_orders": queries.load_completed_orders(db, search_query),
    }


def _has_text_date(raw: str | None, wanted: str) -> bool:
    """쉼표로 이은 날짜 가운데 찾는 글자와 똑같은 것이 있는지 본다."""
    return any(part.strip() == wanted for part in str(raw or "").split(","))


def _any_date(raw: str | None, matches: Callable[[datetime.date], bool]) -> bool:
    """쉼표로 이은 날짜 가운데 조건에 맞는 것이 있는지 본다. 날짜로 읽지 못하는 조각은 건너뛴다."""
    for part in str(raw or "").split(","):
        try:
            day = datetime.datetime.strptime(part.strip(), "%Y-%m-%d").date()
        except ValueError:
            continue
        if matches(day):
            return True
    return False
