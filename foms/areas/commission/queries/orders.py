"""입력값을 저장할 주문을 DB 에서 찾는다."""

from __future__ import annotations

from typing import Any, Optional

from models import Order


def target_order(db, order_id: int) -> Optional[Any]:
    """수수료 입력을 받을 수 있는 주문 — 살아 있는 ERP 주문 · 협력사 주문 아님."""
    return (
        db.query(Order.id)
        .filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True),
                Order.partner_org_id.is_(None))
        .first()
    )
