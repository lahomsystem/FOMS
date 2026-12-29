"""다시 확인할 날 아침에 확인 담당에게 알린다. 1분마다 도는 알림 일꾼이 부른다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import select

from foms.core.clock import now_kst, to_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.notifications.drawing_notice_target import drawing_notice_target
from foms.services.order_hold.access import enabled
from foms.services.order_hold.due import CHECK_DATE, due_hold, ever_dated
from foms.services.order_hold.items import held_lines, names_of
from foms.services.order_hold.notice_rows import add_rows, new_row
from foms.services.order_hold.notice_text import HOLD_CHECK, check_words
from foms.services.order_hold.reasons import SALES, stage_team, team_to_tell
from foms.services.order_hold.scope import held_uids
from foms.services.orders.manager_names import order_manager_label
from foms.services.partners.notify import create_partner_notifications
from models import Notification, NotificationUserState, Order, User

NOTIFICATION_TYPE, TITLE = HOLD_CHECK, "보류 확인하는 날"
PARTNER_CHECK = "PARTNER_HOLD_CHECK"
SEND_HOUR = 9


def remind_holds_to_check(db: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """오늘 다시 확인할 보류를 알린다. 저장(commit)과 폰 알림은 부르는 쪽이 한다.

    Returns:
        ``checked`` 는 찾은 주문 수, ``reminded`` 는 알린 주문 수다. 만든 알림 번호와 받는 사람 번호도 준다.
    """
    now = now or now_kst()
    found: dict[str, Any] = {"checked": 0, "reminded": 0, "created_notification_ids": [], "recipient_user_ids": []}
    if not enabled() or now.hour < SEND_HOUR:
        return found
    today = now.date().isoformat()
    waiting = db.query(Order.id).filter(
        Order.active_filter(), ever_dated(), CHECK_DATE == today, ~_told_today(now)).order_by(Order.id).all()
    found["checked"] = len(waiting)
    for (order_id,) in waiting:
        people = _remind(db, order_id, today, now)
        found["reminded"] += bool(people)
        found["created_notification_ids"] += people
        found["recipient_user_ids"] = sorted({*found["recipient_user_ids"], *(one for ids in people.values() for one in ids)})
    return found


def _told_today(now: datetime.datetime) -> Any:
    """오늘 이미 알린 주문. 확인할 날을 뒤로 미루면 그날 아침에는 다시 알린다."""
    midnight = to_utc_naive(now.replace(hour=0, minute=0, second=0, microsecond=0))
    return select(Notification.id).where(
        Notification.order_id == Order.id, Notification.notification_type.in_((HOLD_CHECK, PARTNER_CHECK)),
        Notification.created_at >= midnight).exists()


def _remind(db: Any, order_id: int, today: str, now: datetime.datetime) -> dict[int, list[int]]:
    """주문 하나를 알린다. 이 주문에서 실패해도 다른 주문은 알린다.

    주문을 잠근 채 다시 보므로, 일꾼 둘이 함께 돌아도 한 번만 간다. 누가 고치는 중인 주문은 다음 차례에 본다.
    """
    try:
        with db.begin_nested():
            order = db.query(Order).filter(Order.id == order_id, Order.active_filter(), ~_told_today(now)).populate_existing(
            ).with_for_update(skip_locked=True).one_or_none()
            hold = due_hold(order, today) if order is not None else {}
            return _tell_owner(db, order, hold) if hold.get("check_date") == today else {}
    except Exception:  # noqa: BLE001 — 주문 하나 때문에 나머지 알림이 멈추지 않게 한다
        log_handled_exception("order hold check reminder")
        return {}


def _tell_owner(db: Any, order: Order, hold: dict[str, Any]) -> dict[int, list[int]]:
    """확인 담당에게 알릴 줄을 만든다. 담당이 없거나 그만뒀으면 그 단계를 맡은 팀이 받는다."""
    owner, reason = hold.get("owner") or {}, hold.get("reason")
    if owner.get("kind") == "partner":
        rows = create_partner_notifications(db, order, PARTNER_CHECK, {"reason": reason})
        if rows:
            return _people_of(db, [row.id for row in rows])
    items = names_of(held_lines(order.structured_data, order.status)) if held_uids(order.structured_data) else []
    return add_rows(db, [new_row(order, check_words(order, reason, items), **_target(db, order, owner))])


def _target(db: Any, order: Order, owner: dict[str, Any]) -> dict[str, Any]:
    if owner.get("kind") == "user":
        user = db.get(User, owner["id"])
        if user is not None and user.is_active:
            return {"target_type": "USER", "target_user_id": user.id}
    team = team_to_tell(owner["id"], order) if owner.get("kind") == "team" else stage_team(order)
    if team != SALES:
        return {"target_team": team}
    label = order_manager_label(order.structured_data, order.manager_name)
    team_code, names, role = drawing_notice_target(db, label, partner=False, order_id=order.id)
    return {"target_team": team_code, "target_manager_name": names, "target_role": role}


def _people_of(db: Any, notification_ids: list[int]) -> dict[int, list[int]]:
    people: dict[int, list[int]] = {notification_id: [] for notification_id in notification_ids}
    states = db.query(NotificationUserState.notification_id, NotificationUserState.user_id).filter(
        NotificationUserState.notification_id.in_(notification_ids))
    for notification_id, user_id in states:
        people[notification_id].append(user_id)
    return people
