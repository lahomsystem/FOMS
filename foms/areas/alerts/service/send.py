"""관리자가 적은 알림을 받을 사람마다 저장하고 보낸다."""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from foms.areas.alerts.schemas.announcement import Announcement, announcement_problem, read_announcement
from foms.core.auth import log_access
from foms.core.notify_people import resolve_notification_recipient_user_ids
from foms.services.audit_message_display import describe_action
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification, User


def send_announcement(db: Any, sender: User, sender_id: Any, data: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """알림을 저장한 뒤 휴대폰과 화면으로 보낸다. 보낼 수 없으면 까닭을 적어 400 으로 답한다."""
    wish = read_announcement(data)
    problem = announcement_problem(wish)
    if problem:
        return {"success": False, "message": problem}, 400
    people, problem = _receivers(db, wish)
    if problem:
        return {"success": False, "message": problem}, 400

    saved = _save_for_each(db, wish, sender, sender_id, people)
    log_access(
        describe_action("NOTIFICATION_SENT", target_label="알림 발송", note=wish.title),
        sender_id,
        auto_commit=False,
        action="NOTIFICATION_SENT", target_type="notification", target_id=None,
        detail={"title": wish.title, "target_type": wish.target_type,
                "target_team": wish.target_team, "recipients": len(saved)},
    )
    db.commit()
    # 휴대폰으로 보내는 워커가 저장된 알림을 다시 읽으므로 저장을 마친 뒤에 맡긴다.
    for notification_id in saved.values():
        enqueue_push_for_notification(notification_id, db=db)
    invalidate_badge_cache_for_user_ids(people)
    shown = _show_now(wish, sender, saved)

    message = f"{len(people)}명에게 알림을 발송했습니다."
    if shown < len(people):
        message += f" (실시간 전송: {shown}명 - 일부는 새로고침 시 확인)"
    return {"success": True, "message": message, "sent_count": len(people), "realtime_sent": shown}, 200


def _receivers(db: Any, wish: Announcement) -> tuple[Collection[int], str | None]:
    """받을 사람과, 아무도 없을 때의 까닭. 이 알림을 꺼 둔 사람은 뺀다."""
    people: Collection[int] = resolve_notification_recipient_user_ids(
        db,
        target_type=wish.target_type,
        target_team=wish.target_team,
        target_user_ids=wish.target_user_ids,
        include_admin=True,
    )
    if not people:
        return people, "수신 대상자가 없습니다."
    turned_off = users_who_turned_off(db, people, wish.kind)
    if turned_off:
        people = [uid for uid in people if uid not in turned_off]
        if not people:
            return people, "받을 사람이 모두 이 알림을 꺼 두었습니다."
    return people, None


def _save_for_each(db: Any, wish: Announcement, sender: User, sender_id: Any, people: Collection[int]) -> dict[int, int]:
    """사람마다 알림을 한 줄씩 저장하고 (받는 사람 → 알림 번호)를 돌려준다. 저장을 마치지는 않는다.

    팀이나 모두에게 보내도 받는 사람 한 명 앞으로 적는다. 그래야 한 사람이 자기 것만 한 번 본다.
    """
    saved: dict[int, int] = {}
    for uid in people:
        notification = Notification(
            order_id=int(wish.order_id) if wish.order_id else None,
            notification_type=wish.kind,
            target_type="USER",
            target_team=wish.target_team,
            target_user_id=uid,
            is_urgent=wish.is_urgent,
            title=wish.title,
            message=wish.message or None,
            created_by_user_id=sender_id,
            created_by_name=str(sender.name or ""),
            is_read=False,
        )
        db.add(notification)
        db.flush()
        # 받는 사람의 상태까지 함께 저장해야 아무도 못 보는 알림이 남지 않는다.
        fan_out_new_notification(db, notification, actor_user_id=sender_id)
        saved[uid] = notification.id
    return saved


def _show_now(wish: Announcement, sender: User, saved: dict[int, int]) -> int:
    """열려 있는 화면에 바로 띄우고 몇 명에게 갔는지 돌려준다."""
    payload = {
        "title": wish.title,
        "message": wish.message,
        "urgent": wish.is_urgent,
        "notification_type": wish.kind,
        "order_id": int(wish.order_id) if wish.order_id else None,
        "created_by_name": str(sender.name or ""),
    }
    if not wish.is_urgent:
        return emit_erp_notification_to_users(list(saved), payload)
    # 급한 알림은 받은 사람이 자기 것을 확인했다고 눌러야 하므로 저마다 자기 알림 번호를 보낸다.
    return sum(
        emit_erp_notification_to_users([uid], dict(payload, notification_id=int(notification_id)))
        for uid, notification_id in saved.items()
    )
