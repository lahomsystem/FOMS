"""주문이 바뀐 것을 확인했다는 기록을 남긴다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.exc import IntegrityError

from foms.areas.production_steps.queries.orders import (
    _audit_production,
    _record_immutable_ack_receipt,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_ACK
from foms.services.orders.gate_helpers import idempotency_receipt_exists
from models import Order, OrderEvent

_SOURCE = "tablet_kanban"


def acknowledge_change(db: Any, order: Order, user_id: Any, body: dict[str, Any], idempotency_key: str | None,
                       answer: dict[str, Any]) -> bool:
    """확인 이벤트와 감사를 남긴다. 새로 남겼으면 True, 같은 키로 이미 남긴 요청이면 False.

    ``answer`` 는 요청 영수증에 함께 적어 둘 답이다. 키가 없으면 누를 때마다 남긴다.
    """
    if idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_ACK, idempotency_key):
        return False
    payload = {"source": _SOURCE}
    if order.deleted_at is not None:
        # 지운 때를 적어 두어야, 되살렸다가 다시 지운 주문이 화면에 또 나타난다.
        payload["deleted_at"] = str(order.deleted_at)
    db.add(OrderEvent(order_id=order.id, event_type="PRODUCTION_CHANGE_ACK", payload=payload,
                      created_by_user_id=user_id))
    if idempotency_key is not None:
        try:
            _record_immutable_ack_receipt(db, user_id, order.id, idempotency_key, body, answer)
        except IntegrityError:  # 같은 키가 동시에 왔다. 먼저 온 요청만 남긴다.
            db.rollback()
            return False
    _audit_production(order, "PRODUCTION_CHANGE_ACKNOWLEDGED", user_id, extra={"source": _SOURCE})
    return True
