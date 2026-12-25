"""part_history.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.step_expand import UNKNOWN_FINISHER
from foms.areas.production_marks.schemas.part_history import (
    HISTORY_CAP,
    MARK_EVENT,
    STEP_EVENT,
)
from models import Order, OrderEvent, User

HISTORY_EVENT_TYPES: tuple[str, ...] = (MARK_EVENT, STEP_EVENT)


def fetch_history_events(db: Any, order_id: int) -> tuple[list[OrderEvent], bool]:
    """그 주문의 카드 · 공정 칸 이벤트(시각 순) — 쿼리 1. 살아 있는 ERP 주문만(지운 주문 · 초안 밖 주문은 빈 목록).

    Returns:
        (이벤트 목록, 상한에서 잘렸는지).
    """
    rows = (
        db.query(OrderEvent)
        .join(Order, Order.id == OrderEvent.order_id)
        .filter(OrderEvent.order_id == order_id, OrderEvent.event_type.in_(HISTORY_EVENT_TYPES),
                Order.active_filter(), Order.is_erp_order.is_(True))
        .order_by(OrderEvent.created_at.desc(), OrderEvent.id.desc())
        .limit(HISTORY_CAP + 1)
        .all()
    )
    truncated = len(rows) > HISTORY_CAP
    return list(reversed(rows[:HISTORY_CAP])), truncated


def _missing_names(db: Any, events: list[OrderEvent]) -> dict[int, str]:
    """이름 스냅샷이 없는 옛 이벤트의 사용자 이름 — 있을 때만 쿼리 1(``id IN``)."""
    ids = sorted({int(e.created_by_user_id) for e in events if e.created_by_user_id is not None
                  and not (isinstance(e.payload, dict) and (e.payload.get("by_name") or e.payload.get(UNKNOWN_FINISHER)))})
    if not ids:
        return {}
    return {int(uid): (name or username) for uid, name, username in
            db.query(User.id, User.name, User.username).filter(User.id.in_(ids)).all()}
