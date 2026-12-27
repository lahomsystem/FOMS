"""도면 이력에서 지금 AS 건의 차수와 마지막 수정 요청을 찾는다."""

from __future__ import annotations

from typing import Any

from foms.services.orders.as_drawing import open_as_cycle_id
from foms.services.orders.as_drawing_sent import latest_round
from models import Order

__all__ = ["last_request", "open_as_round"]


def open_as_round(order: Order) -> dict[str, Any] | None:
    """지금 열린 AS 건의 마지막 도면 차수. 앞선 AS 건에서 그린 도면은 아니다. AS 가 열린 주문만 준다.

    옛 차수에는 어느 건의 것인지 적혀 있지 않아 지금 건의 것으로 본다.
    """
    latest = latest_round(order.structured_data)
    if latest is None:
        return None
    cycle = str(latest.get("cycle_id") or "").strip()
    return latest if not cycle or cycle == open_as_cycle_id(order.structured_data) else None


def last_request(history: object) -> dict[str, Any]:
    """이력에 남은 마지막 수정 요청. 없으면 빈 묶음이다."""
    for entry in reversed(history if isinstance(history, list) else []):
        if isinstance(entry, dict) and entry.get("action") == "REQUEST_REVISION":
            return entry
    return {}
