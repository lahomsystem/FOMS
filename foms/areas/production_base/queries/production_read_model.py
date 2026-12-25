"""지금 열려 있는 제작 회차가 있는 주문을 찾는다."""

from __future__ import annotations

from typing import Any

from models import ProductionRun


def fetch_production_current_run_ids(db: Any, page_rows: list[Any]) -> set[int]:
    """행 목록 가운데 지금 제작 회차가 있는 주문 id 집합. 생산 단계를 '제작대기'와 '제작중'으로 가르는 데 쓴다."""
    if not page_rows:
        return set()
    ids = [o.id for o in page_rows]
    rows = (
        db.query(ProductionRun.order_id)
        .filter(ProductionRun.order_id.in_(ids), ProductionRun.is_current.is_(True))
        .all()
    )
    return {int(r.order_id) for r in rows}
