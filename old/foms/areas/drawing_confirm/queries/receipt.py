"""고객컨펌 완료에 따라오는 알림 줄과 주문 이벤트 줄을 만든다. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from sqlalchemy.orm import Session

from foms.core.notify import fan_out_new_notification
from models import Notification, OrderEvent


def add_receipt_notices(
    db: Session, order_id: int, user_ids: Iterable[int], *, kind: str, title: str, message: str, actor_id: int | None,
    actor_name: str,
) -> list[Notification]:
    """사람마다 알림 줄을 하나씩 만들고 받을 사람을 붙인다. ``user_ids`` 가 비면 도면팀 전체에 한 줄을 보낸다."""
    targets: list[dict[str, Any]] = [{"target_type": "USER", "target_user_id": user_id} for user_id in user_ids]
    rows = [
        Notification(
            order_id=order_id,
            notification_type=kind,
            title=title,
            message=message,
            created_by_user_id=actor_id,
            created_by_name=actor_name or None,
            is_read=False,
            **target,
        )
        for target in targets or [{"target_type": "ORDER", "target_team": "DRAWING"}]
    ]
    db.add_all(rows)
    db.flush()
    for row in rows:
        fan_out_new_notification(db, row, actor_user_id=actor_id)
    return rows


def add_order_event(db: Session, order_id: int, kind: str, payload: dict[str, Any], user_id: int) -> None:
    """주문 이벤트 한 줄을 더한다."""
    db.add(OrderEvent(order_id=order_id, event_type=kind, payload=payload, created_by_user_id=user_id))
