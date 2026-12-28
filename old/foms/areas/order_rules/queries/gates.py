"""단계를 넘기 전에 보는 문 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Optional

from models import OrderMutationReceipt


def idempotency_receipt_exists(db: Any, actor_user_id: Any, policy_id: str, idem_key: Optional[str]) -> bool:
    """이 사람이 이 일을 같은 열쇠로 이미 했는지. 했으면 조건을 다시 보지 않는다.

    같은 요청이 또 오면 단계가 이미 옮겨졌더라도 막지 않고, 저장해 둔 첫 답을 돌려줘야 한다.
    """
    if not idem_key or actor_user_id is None:
        return False
    return (
        db.query(OrderMutationReceipt.read_receipt_id)
        .filter(
            OrderMutationReceipt.actor_user_id == actor_user_id,
            OrderMutationReceipt.policy_id == policy_id,
            OrderMutationReceipt.idempotency_key == idem_key,
        )
        .first()
        is not None
    )
