"""급한 호출을 저장하고 보낸다."""

from __future__ import annotations

import datetime as dt_mod
from typing import Any

from foms.areas.alerts.queries.urgent import calls_since, users_of
from foms.areas.alerts.schemas.urgent_call import read_call
from foms.areas.alerts.service.urgent_targets import why_not_callable
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_action, describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.facts import safe_facts
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.sidefx_outbox import enqueue_side_effect
from models import (
    Notification,
    NotificationEvent,
    NotificationEventType,
    NotificationRecipientSource,
    NotificationUserState,
    Order,
    User,
)

Answer = tuple[dict[str, Any], int]

#: 한 사람이 한 주문으로 한 시간에 부를 수 있는 사람 수. 주문을 고르지 않은 호출은 세지 않는다.
URGENT_MENTION_RATE_PER_HOUR = 5


def send_urgent_call(db: Any, sender: User, data: dict[str, Any], order: Order | None = None) -> Answer:
    """고른 사람 모두를 부른다. 알림과 보낼 일과 기록을 한 번에 저장해, 하나라도 실패하면 아무도 부르지 않는다."""
    try:
        ids, msg = read_call(data, sender.id)
    except ValueError as exc:
        return _refused(str(exc), 400)
    by_id = users_of(db, ids)
    if len(by_id) != len(ids):
        return _refused("대상 사용자를 찾을 수 없습니다.", 404)
    targets = [by_id[uid] for uid in ids]
    problem = why_not_callable(sender, targets)
    if problem:
        return _refused(problem, 422)
    off_ids = users_who_turned_off(db, ids, "URGENT_MENTION")
    # 부른 사람이 알 수 있게, 급한 호출을 꺼 두어 빠진 사람의 이름을 답에 적는다.
    off_names = [str(u.name or "") for u in targets if u.id in off_ids]
    targets = [u for u in targets if u.id not in off_ids]
    if not targets:
        return _everyone_turned_off(off_names)
    if order is not None and _too_many_calls(db, sender.id, order.id, len(targets)):
        return _refused(f"긴급 호출은 주문당 시간당 {URGENT_MENTION_RATE_PER_HOUR}회까지만 보낼 수 있습니다.", 429)
    return _save_and_send(db, sender, targets, msg, order, off_names)


def _refused(message: str, status: int) -> Answer:
    return {"success": False, "message": message}, status


def _everyone_turned_off(names: list[str]) -> Answer:
    who = ", ".join(f"{n}님" for n in names)
    return {"success": False, "message": f"{who}은 긴급 호출을 꺼 두었습니다. 받을 사람이 없어 보내지 않았습니다.",
            "data": {"sent_count": 0, "turned_off_names": names, "all_turned_off": True},
            "error": "ALL_TURNED_OFF"}, 422


def _too_many_calls(db: Any, sender_id: int, order_id: int, count: int) -> bool:
    recent = calls_since(db, sender_id, order_id, now_utc_naive() - dt_mod.timedelta(hours=1))
    return recent + count > URGENT_MENTION_RATE_PER_HOUR


def _save_and_send(
    db: Any, sender: User, targets: list[User], msg: str, order: Order | None, off_names: list[str]
) -> Answer:
    """저장을 마친 뒤에 화면으로 보낸다. 휴대폰으로는 워커가 따로 보낸다."""
    order_id = order.id if order is not None else None
    title = _title(sender, order)
    payloads = []
    for target, (notif, event) in zip(targets, _create_urgent_receipts(db, sender, targets, title, msg, order_id)):
        _queue_urgent_delivery(db, sender, target, notif, event, order)
        payloads.append((target.id, {"title": title, "message": msg, "urgent": True,
                        "notification_type": "URGENT_MENTION", "order_id": order_id,
                        "created_by_name": str(sender.name or ""), "notification_id": int(notif.id)}))
    name = f"{targets[0].name}님" if len(targets) == 1 else f"{len(targets)}명"
    db.commit()
    invalidate_badge_cache_for_user_ids([uid for uid, _ in payloads])
    for uid, payload in payloads:
        emit_erp_notification_to_users([uid], payload)
    return {"success": True, "message": f"{name}에게 긴급 호출을 보냈습니다.",
            "data": {"sent_count": len(payloads), "turned_off_names": off_names, "all_turned_off": False},
            "error": None}, 200


def _title(sender: User, order: Order | None) -> str:
    if order is None:
        return f"[긴급 호출] {sender.name}님이 호출했습니다"
    customer = order.customer_name or f"#{order.id}"
    return f"[긴급 멘션] {sender.name}님이 #{order.id} {customer} 주문에서 호출했습니다"


def _create_urgent_receipts(db: Any, sender: User, targets: list[User], title: str,
                           message: str, order_id: int | None) -> list[tuple[Notification, NotificationEvent]]:
    """사람마다 알림과 받은 상태와 기록을 한꺼번에 만든다. 저장을 마치지는 않는다.

    받을 사람을 이미 다 확인했으므로 사람마다 다시 조회하지 않는다.
    """
    # 휴대폰 잠금 화면에 누가 불렀는지 적을 이름
    facts = safe_facts("urgent_call", actor_name=str(sender.name or "") or None)
    notifications = [Notification(
        order_id=order_id, notification_type="URGENT_MENTION", target_type="USER",
        target_user_id=u.id, is_urgent=True, title=title, message=message,
        created_by_user_id=sender.id, created_by_name=str(sender.name or ""), is_read=False,
        facts=dict(facts) if facts else None,
    ) for u in targets]
    db.add_all(notifications)
    db.flush()
    states = [NotificationUserState(
        notification_id=n.id, user_id=n.target_user_id,
        recipient_source=NotificationRecipientSource.TARGET_USER,
    ) for n in notifications]
    db.add_all(states)
    db.flush()
    events = [NotificationEvent(
        notification_id=s.notification_id, user_state_id=s.id, actor_user_id=sender.id,
        recipient_user_id=s.user_id, event_type=NotificationEventType.CREATED,
    ) for s in states]
    db.add_all(events)
    db.flush()
    return list(zip(notifications, events))


def _queue_urgent_delivery(db: Any, sender: User, target: User, notif: Notification,
                         event: NotificationEvent, order: Order | None) -> None:
    """휴대폰으로 보낼 일을 대기열에 넣고 누가 누구를 불렀는지 기록한다. 저장을 마치지는 않는다."""
    enqueue_side_effect(
        db, source_domain="NOTIFICATION_EVENT", source_id=event.id, effect_type="NOTIFICATION",
        payload={"notification_id": notif.id, "recipient_user_id": target.id,
                 "order_id": notif.order_id, "kind": "URGENT_MENTION"},
        dedupe_key=f"urgent_mention:{notif.id}",
    )
    detail = {"target_user_id": target.id, "notification_id": notif.id}
    if order is not None:
        detail.update(order_audit_context(order))
        label = describe_order_action(order_id=order.id, action="URGENT_MENTION_SENT",
                                      **order_audit_context(order))
    else:
        label = describe_action("URGENT_MENTION_SENT", target_label=f"{target.name}님")
    log_access(label, sender.id, auto_commit=False, action="URGENT_MENTION_SENT",
               target_type="order" if order is not None else "user",
               target_id=order.id if order is not None else target.id, detail=detail, db=db)
