"""고객에게 보낸 상태에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func


def _latest_per_order(db: Any, model: Any, condition: Any, order_ids: list[int], limit: int) -> list[Any]:
    """주문마다 최신 ``limit`` 건을 한 번에 읽는다(최신 순)."""
    newest = (model.created_at.desc(), model.id.desc())
    if len(order_ids) == 1:
        # 주문이 하나면 SQL LIMIT 로 끝낸다.
        return (db.query(model).filter(model.order_id == order_ids[0], condition)
                .order_by(*newest).limit(limit).all())
    rank = func.row_number().over(partition_by=model.order_id, order_by=newest).label("row_rank")
    ranked = (db.query(model.id.label("row_id"), rank)
              .filter(model.order_id.in_(order_ids), condition).subquery())
    return (db.query(model).join(ranked, ranked.c.row_id == model.id)
            .filter(ranked.c.row_rank <= limit).order_by(*newest).all())
