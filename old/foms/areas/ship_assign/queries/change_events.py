"""시공일 바뀜 기록과, 바뀜을 확인했다는 답의 영수증을 읽는다."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from models import OrderEvent, OrderMutationReceipt


def events_of_orders(db: Any, order_ids: list[int], event_types: Collection[str]) -> dict[int, list[OrderEvent]]:
    """주문마다 그 종류의 기록을 한 번에 읽는다. 기록이 없는 주문은 열쇠가 없다."""
    rows = (
        db.query(OrderEvent)
        .filter(OrderEvent.order_id.in_(order_ids), OrderEvent.event_type.in_(event_types))
        .all()
    )
    out: dict[int, list[OrderEvent]] = {}
    for event in rows:
        out.setdefault(event.order_id, []).append(event)
    return out


def stored_answer(db: Any, actor_user_id: Any, policy_id: str, idempotency_key: str) -> dict[str, Any] | None:
    """같은 사람이 같은 요청 열쇠로 이미 받은 답. 없거나 모양이 틀리면 None."""
    row = (
        db.query(OrderMutationReceipt.response_body)
        .filter(
            OrderMutationReceipt.actor_user_id == actor_user_id,
            OrderMutationReceipt.policy_id == policy_id,
            OrderMutationReceipt.idempotency_key == idempotency_key,
        )
        .first()
    )
    if row is None:
        return None
    return row[0] if isinstance(row[0], dict) else None
