"""지금 열려 있는 시공 방문 기록과, 같은 요청이 앞서 끝났는지를 DB 에서 찾는다."""

from typing import Any, Optional

from models import OrderConstructionAttempt, OrderMutationReceipt


def current_attempt(db: Any, order_id: int) -> Optional[OrderConstructionAttempt]:
    """주문에 지금 열려 있는 방문 기록(없으면 None)."""
    return (
        db.query(OrderConstructionAttempt)
        .filter(
            OrderConstructionAttempt.order_id == order_id,
            OrderConstructionAttempt.is_current.is_(True),
        )
        .first()
    )


def receipt_exists(db: Any, actor_user_id: Any, policy_id: str, idem_key: Optional[str]) -> bool:
    """이 사람이 같은 열쇠로 보낸 요청이 앞서 저장됐는가.

    저장됐으면 다시 보낸 요청이다. 그때는 단계가 이미 넘어가 있으므로 단계를 보지 않고 처음 결과를 돌려준다.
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


def read_receipt(db: Any, read_receipt_id: str) -> Optional[OrderMutationReceipt]:
    """번호로 찾은 저장 영수증(없으면 None)."""
    return db.query(OrderMutationReceipt).filter(OrderMutationReceipt.read_receipt_id == read_receipt_id).first()


def sealed_evidence(db: Any, order_id: int, statuses: tuple[str, ...]) -> list[Any]:
    """주문의 방문 가운데 상태가 `statuses` 인 것들에 담긴 증빙 묶음."""
    rows = (db.query(OrderConstructionAttempt.evidence)
            .filter(OrderConstructionAttempt.order_id == order_id,
                    OrderConstructionAttempt.status.in_(statuses)).all())
    return [evidence for (evidence,) in rows]
