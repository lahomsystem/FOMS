"""협력사가 고치는 품목 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any

from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders.item_identity import get_or_create_identity
from foms.services.orders.structured_item_uid import item_uid_of
from models import Notification, OrderAttachment


def _remap_item_attachments(db, order_id: int, old_items: list, new_items: list) -> int:
    """품목에 묶인 첨부를 uid 로 새 자리에 옮긴다. 옮긴(또는 공통이 된) 첨부 수를 돌려준다."""
    new_index = {item_uid_of(it): i for i, it in enumerate(new_items) if item_uid_of(it)}
    slot_ids = {i: get_or_create_identity(db, order_id, i).id for i in range(len(new_items))}
    moved = 0
    rows = db.query(OrderAttachment).filter(OrderAttachment.order_id == order_id,
                                            OrderAttachment.item_index.isnot(None)).all()
    for att in rows:
        old_i = att.item_index
        uid = item_uid_of(old_items[old_i]) if 0 <= old_i < len(old_items) else None
        target = new_index.get(uid) if uid else (old_i if old_i < len(new_items) else None)
        target_id = slot_ids.get(target) if target is not None else None
        if (target, target_id) != (att.item_index, att.item_id):
            att.item_index, att.item_id = target, target_id
            moved += 1
    return moved


def _notify_cs(db, user: Any, order_id: int, customer: str, count: int, team: str = "CS") -> None:
    notification = Notification(
        order_id=order_id,
        notification_type="PARTNER_ORDER_ITEMS_EDITED",
        target_team=team,
        title="협력사 품목 고침",
        message=f"[협력사] 주문 #{order_id}" + (f" ({customer})" if customer else "")
        + f" 품목을 고쳤습니다(지금 {count}개). 확인해 주세요.",
        created_by_user_id=user.id,
        created_by_name=f"{user.name} (협력사)",
    )
    db.add(notification)
    db.flush()
    fan_out_new_notification(db, notification, actor_user_id=user.id)
