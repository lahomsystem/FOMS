"""완료와 불량 처리를 적기 전에 잠가 읽는 줄."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.defect_board_read import visible_orders
from models import Order, ProductionDefect


def lock_undeleted_order(db: Any, order_id: int) -> Order | None:
    """지운 때가 비어 있는 주문을 잠가 새로 읽는다. 없으면 None."""
    return (db.query(Order).filter(Order.id == order_id, Order.deleted_at.is_(None))
            .populate_existing().with_for_update().one_or_none())


def lock_defect(db: Any, order_id: int, defect_id: int) -> Any:
    """그 주문의 불량 줄과 주문. 불량 줄만 잠근다. 없거나 불량 화면에 보이지 않는 주문이면 None.

    둘이 동시에 누르면 나중 사람은 여기서 기다렸다가 먼저 저장된 값을 읽는다.
    """
    return (db.query(ProductionDefect, Order).join(Order, Order.id == ProductionDefect.order_id)
            .filter(ProductionDefect.id == defect_id, ProductionDefect.order_id == order_id, visible_orders())
            .with_for_update(of=ProductionDefect).one_or_none())
