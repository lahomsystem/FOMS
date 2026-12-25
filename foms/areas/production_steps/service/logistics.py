"""출고 상태를 바꾼다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
)
from foms.services.orders.order_transition_service import transition_order
from foms.services.orders.state_axes import read_logistics
from models import Order


def change_logistics(db: Any, order: Order, target: str, user_id: Any,
                     payload: dict[str, Any], idempotency_key: str | None) -> None:
    """출고 상태를 지금 값에서 ``target`` 으로 옮긴다. 주 단계는 그대로다.

    Raises:
        TransitionError: 모르는 상태이거나 전이할 수 없다.
        RevisionError: 다른 사람이 먼저 바꿨거나 같은 키로 다른 내용을 보냈다.
    """
    transition_order(
        db, command_id="SET_LOGISTICS_STATUS", order_id=order.id,
        actor_user_id=user_id,
        expected_from=read_logistics(order),
        target_value=target,
        scope_hash=_scope_hash("SET_LOGISTICS_STATUS", order.id),
        request_hash=_request_hash(payload),
        idempotency_key=idempotency_key,
    )
