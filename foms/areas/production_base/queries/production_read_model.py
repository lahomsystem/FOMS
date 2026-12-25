"""production_read_model.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from models import ProductionRun


def fetch_production_current_run_ids(db: Any, page_rows: list[Any]) -> set[int]:
    """행 목록 중 current production run 이 있는 주문 id 집합(쿼리 1회, 캐시 없음).

    행 DTO(``build_production_home_enriched_rows``)·묘비 버킷이 PRODUCTION 단계를 제작대기/제작중으로
    가르는 데 쓴다. 빈 목록이면 쿼리 없이 빈 set.
    """
    if not page_rows:
        return set()
    ids = [o.id for o in page_rows]
    rows = (
        db.query(ProductionRun.order_id)
        .filter(ProductionRun.order_id.in_(ids), ProductionRun.is_current.is_(True))
        .all()
    )
    return {int(r.order_id) for r in rows}
