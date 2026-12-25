"""단계를 넘기 전에 보는 문 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Optional

from models import OrderMutationReceipt


def idempotency_receipt_exists(db: Any, actor_user_id: Any, policy_id: str, idem_key: Optional[str]) -> bool:
    """(actor, policy, key) receipt 존재 여부. 존재하면 이 요청은 replay(전제 게이트 skip).

    same-key transport 재시도는 첫 전이로 stage 가 이미 advance 됐어도 stage 게이트가 아니라
    전이 엔진의 idempotency replay 로 저장된 성공을 돌려줘야 한다(§E2E "same key replay 200").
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
