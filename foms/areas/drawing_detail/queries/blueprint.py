"""주문에 붙은 도면 한 장을 적고 지운다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

import datetime
from typing import Optional

from sqlalchemy.orm import Session

from models import Order, OrderAttachment, OrderEvent


def find_order(session: Session, order_id: int) -> Optional[Order]:
    """번호로 주문을 찾는다. 지운 주문도 준다."""
    return session.query(Order).filter(Order.id == order_id).first()


def _new_event(
    session: Session, order_id: int, event_type: str, payload: dict,
    actor_user_id: Optional[int], now: datetime.datetime,
) -> OrderEvent:
    """OrderEvent 를 추가·flush 해 id 를 확보한다(STORAGE_DELETE FK source)."""
    event = OrderEvent(
        order_id=order_id, event_type=event_type, payload=payload,
        created_by_user_id=actor_user_id, created_at=now,
    )
    session.add(event)
    session.flush()
    return event


def _remove_attachment(
    session: Session, order_id: int, attachment_id: Optional[int], object_key: Optional[str]
) -> None:
    """교체/삭제된 blueprint 의 OrderAttachment row 를 제거한다(R2 blob 은 outbox 소관)."""
    q = session.query(OrderAttachment).filter(OrderAttachment.order_id == order_id)
    if attachment_id is not None:
        q = q.filter(OrderAttachment.id == attachment_id)
    elif object_key:
        q = q.filter(OrderAttachment.storage_key == object_key)
    else:
        return
    for att in q.all():  # ORM delete(session-sync) — stale identity-map row 방지.
        session.delete(att)
