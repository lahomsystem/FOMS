"""주문에 붙은 도면 한 장을 적고 지운다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

import datetime
from typing import Optional

from sqlalchemy.orm import Session

from models import Order, OrderAttachment, OrderEvent


def find_order(session: Session, order_id: int) -> Optional[Order]:
    """번호로 주문을 찾는다. 지운 주문도 준다."""
    return session.query(Order).filter(Order.id == order_id).first()


def new_event(
    session: Session, order_id: int, event_type: str, payload: dict,
    actor_user_id: Optional[int], now: datetime.datetime,
) -> OrderEvent:
    """``OrderEvent`` 를 넣고 flush 해서 id 를 받는다(``STORAGE_DELETE`` 예약이 이 id 를 가리킨다)."""
    event = OrderEvent(
        order_id=order_id, event_type=event_type, payload=payload,
        created_by_user_id=actor_user_id, created_at=now,
    )
    session.add(event)
    session.flush()
    return event


def remove_attachment(
    session: Session, order_id: int, attachment_id: Optional[int], object_key: Optional[str]
) -> None:
    """바꾸거나 지운 도면의 ``OrderAttachment`` 줄을 없앤다(저장소 파일은 예약해 둔 일이 지운다)."""
    q = session.query(OrderAttachment).filter(OrderAttachment.order_id == order_id)
    if attachment_id is not None:
        q = q.filter(OrderAttachment.id == attachment_id)
    elif object_key:
        q = q.filter(OrderAttachment.storage_key == object_key)
    else:
        return
    for att in q.all():  # ORM 으로 하나씩 지워 세션에 낡은 객체가 남지 않게 한다.
        session.delete(att)
