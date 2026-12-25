"""저장을 막아야 하는 경우를 가린다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import load_only

from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Order


def can_read_ref_order(db: Any, user: Any, ref_id: Optional[int]) -> bool:
    """기준 주문 ``ref_id`` 를 ``user`` 가 읽을 수 있나(없는 번호는 ``user_can_read_order(user, None)`` 판정)."""
    if ref_id is None:
        return False
    # 판정이 읽는 칸(id · partner_org_id)만 — 기준 주문의 structured_data(JSONB)는 읽지 않는다.
    ref_order = (db.query(Order).options(load_only(Order.id, Order.partner_org_id))
                 .filter(Order.id == ref_id).first())
    return user_can_read_order(user, ref_order)
