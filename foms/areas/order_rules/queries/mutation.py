"""주문을 바꾸는 하나뿐인 문. 같은 요청이 두 번 와도 한 번만 바꾸고, 그사이 남이 바꿨으면 알린다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from models import Order, OrderMutationReceipt


def _lookup_receipt(
    session: Session, actor_user_id: int, policy_id: str, idempotency_key: str
) -> Optional[OrderMutationReceipt]:
    """(actor, policy, key) 로 기존 receipt 를 조회(없으면 None)."""
    return (
        session.query(OrderMutationReceipt)
        .filter(
            OrderMutationReceipt.actor_user_id == actor_user_id,
            OrderMutationReceipt.policy_id == policy_id,
            OrderMutationReceipt.idempotency_key == idempotency_key,
        )
        .one_or_none()
    )


def lock_order_row(session: Session, order_id: int) -> Optional[Order]:
    """라우트의 **첫** 주문 조회 — ``FOR UPDATE`` 로 잠근 최신 행(없으면 None).

    읽기·권한 검사·상태 검사·deepcopy 를 모두 이 잠금 **뒤에** 하게 해 lost update 를
    막는다. 잠그기 전에 읽은 값으로 판정·계산하면, 잠금을 기다리는 사이 커밋된 남의 쓰기를
    못 본 채 옛 dict 를 되쓴다(엔진은 clean 객체만 비우므로 콜백 전에 dirty 로 만든 값은
    못 고친다). ``populate_existing`` 은 identity map 의 낡은 값을 최신 행으로 덮는다.
    SQLite 레인에서는 ``FOR UPDATE`` 가 무시된다(단일 writer). 선례:
    ``erp_orders_structured._lock_draft_row``.
    """
    return (
        session.query(Order)
        .filter(Order.id == order_id)
        .populate_existing()
        .with_for_update()
        .first()
    )
