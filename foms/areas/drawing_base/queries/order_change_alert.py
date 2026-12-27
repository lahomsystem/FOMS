"""주문이 바뀌었다는 도면 알림에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

import datetime as _dt
from typing import Optional

from sqlalchemy.orm import Session

from models import Notification

NOTIFICATION_TYPE = "ERP_ORDER_CHANGED"
DEBOUNCE_SECONDS = 60


def find_mergeable_notification(
    db: Session,
    order_id: int,
    *,
    actor_user_id: Optional[int],
    now: _dt.datetime,
) -> Optional[Notification]:
    """같은 주문을 같은 사람이 고쳐 최근 60초 안에 만든 ``ERP_ORDER_CHANGED`` 알림을 찾는다."""
    q = (
        db.query(Notification)
        .filter(
            Notification.order_id == order_id,
            Notification.notification_type == NOTIFICATION_TYPE,
        )
        .order_by(Notification.id.desc())
    )
    prev = q.first()
    if prev is None:
        return None
    if actor_user_id is not None and prev.created_by_user_id != actor_user_id:
        return None
    created = prev.created_at
    if created is None:
        return None
    if (now - created).total_seconds() > DEBOUNCE_SECONDS:
        return None
    return prev
