"""이미 처리한 방문 결과 요청의 영수증을 찾는다."""

from __future__ import annotations

from typing import Any

from foms.api.cs.as_orders import POLICY_AS_VERDICT
from foms.services.orders.as_cycle_service import POLICY_AS_COMPLETE
from models import OrderMutationReceipt


def find_receipt(db: Any, user_id: Any, key: str | None, scope: str) -> OrderMutationReceipt | None:
    """같은 사람 · 같은 요청 번호 · 이 경로의 영수증(완결은 건 끝내기 정책, 미결은 판정 정책으로 남는다)."""
    if not key or user_id is None:
        return None
    return (db.query(OrderMutationReceipt)
            .filter(OrderMutationReceipt.actor_user_id == user_id,
                    OrderMutationReceipt.policy_id.in_((POLICY_AS_COMPLETE, POLICY_AS_VERDICT)),
                    OrderMutationReceipt.idempotency_key == key,
                    OrderMutationReceipt.scope_hash == scope)
            .first())
