"""수정 요청에 쓸 주문을 읽고, 도면팀 알림 줄과 감사 기록 줄을 만든다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.core.notify import fan_out_new_notification
from foms.core.order_doc import lock_order_row
from models import Notification, Order, SecurityLog


def lock_living_order(db: Session, order_id: int) -> Order | None:
    """주문을 잠그고 읽는다. 없거나 지운 주문이면 ``None``."""
    order = lock_order_row(db, order_id)
    if not order or order.status == "DELETED" or order.deleted_at is not None:
        return None
    return order


def add_drawing_team_notice(
    db: Session, order_id: int, *, kind: str, title: str, message: str, actor_id: int | None, actor_name: str,
) -> Notification:
    """도면팀에 갈 알림 줄을 만들고 받을 사람을 붙인다. 저장(commit)은 부른 쪽이 한다.

    받을 사람을 같은 저장에 붙여야 아무에게도 안 보이는 알림이 남지 않는다.
    """
    notice = Notification(
        order_id=order_id,
        notification_type=kind,
        target_team="DRAWING",
        title=title,
        message=message,
        created_by_user_id=actor_id,
        created_by_name=actor_name,
    )
    db.add(notice)
    db.flush()
    fan_out_new_notification(db, notice, actor_user_id=actor_id)
    return notice


def add_log(db: Session, user_id: int | None, message: str) -> None:
    """감사 기록 한 줄을 더한다."""
    db.add(SecurityLog(user_id=user_id, message=message))
