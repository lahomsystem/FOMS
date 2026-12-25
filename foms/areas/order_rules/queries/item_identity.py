"""품목 번호 표를 읽고 쓴다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from models import OrderItemIdentity

# 오류는 본체가 하나여야 옛 코드의 except 로도 잡힌다. 그래서 옛 모듈의 클래스를 불러 쓴다.
from foms.services.orders.item_identity import ItemIdentityError


def get_or_create_identity(
    session: Session, order_id: int, item_index: int
) -> OrderItemIdentity:
    """(order_id, item_index) 슬롯의 활성 identity 를 반환, 없으면 새 UUID 를 발급한다.

    ``uq_order_item_identity_active`` partial unique 덕에 멱등하다 — 이미 활성 identity 가
    있으면 그대로 돌려주고, 없을 때만 새 UUID row 를 flush 한다.

    Args:
        session: DB 세션.
        order_id: identity 를 묶을 주문 id.
        item_index: 아이템 슬롯 좌표(발급 시점 provenance). 음수는 발급하지 않는다.

    Returns:
        활성 :class:`~models.OrderItemIdentity`.

    Raises:
        ItemIdentityError: ``item_index`` 가 음수(유효 슬롯 아님).
    """
    if item_index is None or item_index < 0:
        raise ItemIdentityError(
            f"cannot issue identity for non-slot item_index {item_index!r}."
        )
    existing = (
        session.query(OrderItemIdentity)
        .filter_by(order_id=order_id, item_index=item_index, is_active=True)
        .one_or_none()
    )
    if existing is not None:
        return existing
    identity = OrderItemIdentity(
        id=str(uuid.uuid4()),
        order_id=order_id,
        item_index=item_index,
        is_active=True,
        created_at=now_utc_naive(),
    )
    session.add(identity)
    session.flush()
    return identity


def resolve_active_item_id(
    session: Session, order_id: int, item_index: Optional[int]
) -> Optional[str]:
    """(order_id, item_index) 슬롯의 활성 identity UUID(없으면 None).

    date-sync 가 일정 row 를 rebuild 할 때, read-model 이 결합을 조회할 때 쓰는 lookup 이다.
    새 identity 를 발급하지 않는다(순수 조회) — 발급은 backfill/runtime write 소관이다.

    Args:
        session: DB 세션.
        order_id: 주문 id.
        item_index: 아이템 슬롯 좌표. ``None``(공통) 이면 즉시 None.

    Returns:
        활성 identity UUID 문자열, 또는 None.
    """
    if item_index is None:
        return None
    row = (
        session.query(OrderItemIdentity.id)
        .filter_by(order_id=order_id, item_index=item_index, is_active=True)
        .one_or_none()
    )
    return row[0] if row is not None else None
