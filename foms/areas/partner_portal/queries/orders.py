"""협력사의 주문 등록 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any

from foms.areas.partner_portal.schemas.orders import PARTNER_ORDER_NOTIFICATION_TYPE
from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification, Order, User


def notify_partner_teams(db, user: User, order_id: int, messages: Any, *, title: str = "협력사 새 주문") -> None:
    """팀 벨 목록에 협력사 주문 알림(팀, 문장) 묶음을 1건씩 남긴다(호출자가 commit)."""
    # 종 목록 제목은 `협력사 새 주문 — 고객 이름` 꼴.
    order = db.get(Order, order_id)
    customer = str(getattr(order, "customer_name", "") or "").strip()
    if customer:
        title = f"{title} — {customer}"
    for team, message in messages:
        notification = Notification(
            order_id=order_id,
            notification_type=PARTNER_ORDER_NOTIFICATION_TYPE,
            target_team=team,
            title=title,
            message=message,
            created_by_user_id=user.id,
            created_by_name=f"{user.name} (협력사)",
        )
        db.add(notification)
        db.flush()
        fan_out_new_notification(db, notification, actor_user_id=user.id)
