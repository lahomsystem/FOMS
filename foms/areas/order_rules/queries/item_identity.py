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
    """품목 자리의 살아 있는 품목 번호를 준다. 없으면 새로 만든다.

    ``uq_order_item_identity_active`` 가 자리마다 하나만 있게 지키므로 여러 번 불러도 된다.

    :param session: DB 세션.
    :param order_id: 주문 번호.
    :param item_index: 품목 자리. 음수는 안 된다.
    :return: :class:`~models.OrderItemIdentity`.
    :raises ItemIdentityError: ``item_index`` 가 음수일 때.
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
    """품목 자리의 살아 있는 품목 번호를 찾는다. 새로 만들지는 않는다.

    :param session: DB 세션.
    :param order_id: 주문 번호.
    :param item_index: 품목 자리. ``None``(주문 공통)이면 None 을 준다.
    :return: 품목 번호 또는 None.
    """
    if item_index is None:
        return None
    row = (
        session.query(OrderItemIdentity.id)
        .filter_by(order_id=order_id, item_index=item_index, is_active=True)
        .one_or_none()
    )
    return row[0] if row is not None else None
