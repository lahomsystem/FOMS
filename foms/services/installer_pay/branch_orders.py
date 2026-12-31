"""설치 시공비 — 지사가 실측한 주문 고르기(수당-002).

담당자가 여럿이면 대표 한 명에게만 붙인다(정산은 대표 한 명 — :mod:`foms.services.orders.manager_names`). 이름은 띄어쓰기를 빼고
견준다. 달 셈(:mod:`branch_pay`)과 밤 거리 재기(:mod:`distance`)가 같이 쓴다.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import selectinload

from foms.services.measurement_dates import extract_all_measurement_dates
from foms.services.orders.manager_names import order_manager_names
from models import Order, OrderScheduleDate

__all__ = ["branch_labels", "branch_order_query", "is_branch_order", "measure_days", "squeeze"]


def squeeze(text: Any) -> str:
    return "".join(str(text or "").split()).lower()


def branch_order_query(db: Any, labels: Iterable[str], first: str, last: str, extra_ids: Iterable[int] = ()) -> Any:
    """그 사이에 실측일이 있고 담당자 칸에 지사 이름이 든 주문(자가 실측 · 초안 뺌) 또는 고친 기록이 붙은 주문.

    담당자는 여기서 넓게 고르고 :func:`is_branch_order` 가 대표 한 명으로 다시 가른다. 휴지통 주문도 읽는다 —
    다녀온 뒤에 지운 집은 실측비를 준다.
    """
    dated = db.query(OrderScheduleDate.order_id).filter(OrderScheduleDate.kind == "measurement",
                                                        OrderScheduleDate.date >= first, OrderScheduleDate.date <= last)
    cells = [func.lower(func.replace(func.coalesce(cell, ""), " ", ""))
             for cell in (Order.manager_name, Order.structured_data["parties"]["manager"]["name"].as_string())]
    named = or_(*[cell.contains(label, autoescape=True) for cell in cells for label in sorted(set(labels)) if label])
    return (db.query(Order).options(selectinload(Order.schedule_dates))
            .filter(Order.active_including_trashed_filter(),
                    or_(and_(Order.id.in_(dated), Order.is_self_measurement.isnot(True), named),
                        Order.id.in_(sorted(set(extra_ids)) or [-1])))
            .order_by(Order.id))


def branch_labels(worker: Mapping[str, Any]) -> list[str]:
    return [squeeze(n) for n in [worker.get("name"), *(worker.get("aliases") or [])] if squeeze(n)]


def is_branch_order(order: Any, labels: list[str]) -> bool:
    """담당자(여럿이면 대표 한 명)가 그 지사인가. 정산은 대표 한 명에게만 붙는다."""
    names = order_manager_names(order.structured_data, order.manager_name)
    return bool(names) and squeeze(names[0]) in labels and not order.is_self_measurement


def measure_days(order: Any, month: str) -> list[str]:
    """그 달 실측일들. 휴지통 주문은 지운 날보다 앞의 것만."""
    gone = str(order.deleted_at or "")[:10]
    if not gone and order.status == "DELETED":
        return []
    return sorted({d for d in extract_all_measurement_dates(order) if d[:7] == month and (not gone or d < gone)})
