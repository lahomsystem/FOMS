"""start_rollback.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.schemas.start_run import STARTED_EVENT, VIA_PART_MARKS
from models import OrderEvent


def _opened_by_cards(db: Any, order_id: int, run: Any) -> bool:
    """그 회차를 연 것이 도면인지 — 가장 최근 ``PRODUCTION_STARTED`` 가 도면 길이고 이 회차가 열린 때보다 앞서지 않음(쿼리 1)."""
    last = (db.query(OrderEvent.payload, OrderEvent.created_at)
            .filter(OrderEvent.order_id == int(order_id), OrderEvent.event_type == STARTED_EVENT)
            .order_by(OrderEvent.id.desc()).first())
    if last is None or run.started_at is None or last.created_at is None:
        return False
    payload = last.payload if isinstance(last.payload, dict) else {}
    return payload.get("via") == VIA_PART_MARKS and last.created_at >= run.started_at
