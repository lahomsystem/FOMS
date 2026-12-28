"""발행 전 명세서에서 옵션을 바로잡는다 — DB 읽고 쓰기."""

from __future__ import annotations

from models import OrderItemOption


def _rows(db, order_id: int) -> dict[tuple[str, str], OrderItemOption]:
    rows = db.query(OrderItemOption).filter(OrderItemOption.order_id == order_id).all()
    return {(r.item_uid, r.stage): r for r in rows}
