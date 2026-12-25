"""고친 도면 다시 보내기에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from models import ProductionPartMark


def load_marks(db: Any, order_id: int) -> list[Any]:
    """그 주문 파트 표시 줄(쿼리 1 — 잠금 아래)."""
    return db.query(ProductionPartMark).filter(ProductionPartMark.order_id == int(order_id)).all()
