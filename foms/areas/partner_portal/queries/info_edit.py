"""협력사가 고치는 주문 정보 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any

from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification


def _notify_cs(db, user: Any, order_id: int, customer: str, team: str = "CS") -> None:
    notification = Notification(
        order_id=order_id,
        notification_type="PARTNER_ORDER_INFO_EDITED",
        target_team=team,
        title="협력사 주문 정보 고침",
        message=f"[협력사] 주문 #{order_id}" + (f" ({customer})" if customer else "")
        + " 고객 · 주소 · 실측 정보를 고쳤습니다. 확인해 주세요.",
        created_by_user_id=user.id,
        created_by_name=f"{user.name} (협력사)",
    )
    db.add(notification)
    db.flush()
    fan_out_new_notification(db, notification, actor_user_id=user.id)
