"""설치 시공비 — 지사가 실측한 주문 고르기(수당-002).

담당자가 여럿이면 대표 한 명에게만 붙인다(정산은 대표 한 명 — :mod:`foms.services.orders.manager_names`). 이름은 띄어쓰기를 빼고
견준다. 달 셈(:mod:`branch_pay`)과 밤 거리 재기(:mod:`distance`)가 같이 쓴다.
"""
from __future__ import annotations

from typing import Any, Mapping

from foms.areas.crew_pay.queries.branch_orders import branch_order_query
from foms.services.measurement_dates import extract_all_measurement_dates
from foms.services.orders.manager_names import order_manager_names

__all__ = ["branch_labels", "branch_order_query", "is_branch_order", "measure_days", "squeeze"]


def squeeze(text: Any) -> str:
    return "".join(str(text or "").split()).lower()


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
