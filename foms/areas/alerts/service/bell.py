"""종 목록의 줄과 종 숫자를 만들고, 끊긴 동안 온 알림 가운데 다시 띄울 것을 고른다."""

from __future__ import annotations

import datetime as dt_mod
import time
from typing import Any

from foms.areas.alerts.queries.bell import (
    orders_of,
    unread_count,
    waiting_interrupts,
    waiting_urgent,
)
from foms.areas.notify.service.badge import BADGE_CACHE_TTL_SECONDS
from foms.areas.notify.service.link_target import notification_target
from foms.areas.notify.service.measure_same_day_payload import (
    build_measure_same_day_payload,
)
from foms.areas.notify.service.shared import mark_alert_entry, user_id_is_muted
from foms.areas.notify.service.viewer_text import viewer_message
from foms.core.db import get_db
from foms.services.datetime_kst import (
    format_datetime_kst,
    get_today_kst,
    now_utc_naive,
    to_utc_naive,
)
from foms.services.notifications.badge_cache import _badge_cache
from foms.services.order_date_sync import collect_order_schedule_date_specs
from foms.services.production.part_access import is_part_admin
from models import Notification, NotificationUserState, Order, User

INTERRUPT_LIMIT = 5
URGENT_LIMIT = 5
URGENT_WINDOW = dt_mod.timedelta(hours=24)


def bell_link(
    notification: Any, order_structured_data: Any, recipient: User | None = None, *,
    phone: bool = False, freelancer: bool = False,
) -> dict[str, Any]:
    """종 목록 한 줄의 누를 곳(네 칸). 계산은 ``link_target.notification_target`` 하나가 한다(조회 0)."""
    link = notification_target(
        notification, order_structured_data, recipient, phone=phone, freelancer=freelancer,
    ).as_api_dict()
    link["deep_link_url"] = mark_alert_entry(link["deep_link_url"])  # 협력사 거르기를 쉬게 하는 알림 표시
    return link


def bell_row(notification: Notification, state: NotificationUserState, order_data: Any, viewer: User, *,
             phone: bool, freelancer: bool) -> dict[str, Any]:
    """종 목록 한 줄. 여러 사람이 같은 알림을 함께 받으므로 읽음 · 보관 · 확인은 보는 사람의 상태로 적는다."""
    return {
        **notification.to_dict(),
        "message": viewer_message(notification, viewer),
        "is_read": state.read_at is not None,
        "read_at": format_datetime_kst(state.read_at),
        "archived_at": format_datetime_kst(state.archived_at),
        "ack_at": format_datetime_kst(state.ack_at),
        **bell_link(notification, order_data, recipient=viewer, phone=phone, freelancer=freelancer),
    }


def badge_count(user_id: Any) -> int:
    """종에 띄울 숫자. 화면마다 자주 물으므로 사람마다 30초 동안 기억한다."""
    if user_id is None:
        return 0
    now_ts = time.time()
    cached = _badge_cache.get(user_id)
    if cached is not None and cached[1] > now_ts:
        return cached[0]
    db = get_db()
    if user_id_is_muted(db, user_id):
        return 0
    count = unread_count(db, user_id)
    _badge_cache[user_id] = (count, now_ts + BADGE_CACHE_TTL_SECONDS)
    return count


def interrupts_to_show(db: Any, user_id: Any) -> list[dict[str, Any]]:
    """오늘 온 확인창 알림 가운데 아직 확인하지 않은 것. 화면에 바로 띄울 때와 같은 모양으로 준다."""
    today_start = to_utc_naive(
        dt_mod.datetime.combine(get_today_kst(), dt_mod.time.min),
        assume_utc_if_naive=False,
    )
    # 지난 주문을 거르고도 다 채울 수 있게 넉넉히 읽는다.
    notifications = waiting_interrupts(db, user_id, today_start, INTERRUPT_LIMIT * 4)
    orders = orders_of(db, notifications)
    today = get_today_kst().isoformat()
    items: list[dict[str, Any]] = []
    for notification in notifications:
        order = orders.get(notification.order_id)
        if order is None or not _measured_on(order, today):
            continue
        items.append(
            build_measure_same_day_payload(
                order,
                notification_id=notification.id,
                added_by=notification.created_by_name or "",
                added_at=notification.created_at,
            )
        )
        if len(items) >= INTERRUPT_LIMIT:
            break
    return items


def _measured_on(order: Order, day: str) -> bool:
    """지워지거나 취소되지 않았고 그날 실측이 있는 주문인가."""
    if getattr(order, "deleted_at", None):
        return False
    if str(getattr(order, "status", "") or "").upper() in ("DELETED", "CANCELLED"):
        return False
    return any(
        spec.get("kind") == "measurement" and str(spec.get("date") or "") == day
        for spec in collect_order_schedule_date_specs(order)
    )


def urgent_to_show(db: Any, user_id: Any, viewer: User | None) -> list[dict[str, Any]]:
    """하루 안에 온 급한 알림 가운데 아직 확인하지 않은 것. 관리자는 생산 현장 알람을 받지 않으니 빼고 준다."""
    notifications = waiting_urgent(
        db, user_id, now_utc_naive() - URGENT_WINDOW, URGENT_LIMIT, with_floor_alarms=not is_part_admin(viewer),
    )
    return [
        {
            "urgent": True,
            "notification_id": int(n.id),
            "notification_type": n.notification_type,
            "title": n.title or "",
            "message": n.message or "",
            "order_id": int(n.order_id) if n.order_id else None,
            "created_by_name": n.created_by_name or "",
        }
        for n in notifications
    ]
