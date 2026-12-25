"""주문을 바꾸는 하나뿐인 문. 같은 요청이 두 번 와도 한 번만 바꾸고, 그사이 남이 바꿨으면 알린다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Order, OrderMutationReadResource, OrderMutationReceipt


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


def _expire_clean_cached_orders(session: Session, order_ids: Sequence[int]) -> None:
    """identity map 의 clean Order(대상 id)만 expire — 잠금 조회가 최신 행으로 다시 채운다."""
    wanted = set(order_ids)
    for obj in list(session.identity_map.values()):
        if not isinstance(obj, Order):
            continue
        state = sa_inspect(obj)
        ident = state.identity
        if not ident or ident[0] not in wanted:
            continue
        if session.is_modified(obj):
            continue
        session.expire(obj)


def lock_orders(session: Session, order_ids: Sequence[int]) -> list[Order]:
    """주문을 번호 차례로 잠그고 가장 최근 값을 돌려준다. 없는 번호는 빠진다.

    잠금 조회는 세션에 이미 있는 낡은 객체를 새로 채우지 않는다. 그대로 두면 낡은 문서를 통째로 되쓰고
    판 번호도 낡은 것과 견준다. 그래서 고치지 않은 객체는 먼저 비운다. 부르는 쪽이 이미 고친 객체는
    그 값이 지워지지 않게 건드리지 않는다.
    """
    _expire_clean_cached_orders(session, order_ids)
    return (
        session.query(Order)
        .filter(Order.id.in_(order_ids))
        .order_by(Order.id.asc())
        .with_for_update()
        .all()
    )


def save_receipt(session: Session, receipt: OrderMutationReceipt) -> Optional[OrderMutationReceipt]:
    """영수증을 적는다. 같은 열쇠의 요청이 먼저 적었으면 이번 변경을 되돌리고 먼저 적힌 영수증을 돌려준다.

    서로 다른 주문을 같은 열쇠로 한꺼번에 보내면 주문 잠금으로는 막지 못한다. 그때 표의 유일 조건이 여기서 막는다.
    읽기 자원보다 먼저 내려보내야 그 줄들이 이 영수증을 가리킬 수 있다.
    """
    actor_user_id, policy_id, key = receipt.actor_user_id, receipt.policy_id, receipt.idempotency_key
    session.add(receipt)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        winner = None if key is None else _lookup_receipt(session, actor_user_id, policy_id, key)
        if winner is None:
            raise
        return winner
    return None


def save_read_resources(session: Session, read_receipt_id: str, resources: Sequence[Mapping[str, Any]]) -> None:
    """영수증에 딸린 주문마다 새 판 번호와 비울 캐시 이름을 적는다."""
    for res in resources:
        session.add(
            OrderMutationReadResource(
                read_receipt_id=read_receipt_id,
                order_id=res["order_id"],
                resulting_version=res["resulting_version"],
                changed_cache_families_json=res["changed_cache_families"],
            )
        )
    session.flush()
