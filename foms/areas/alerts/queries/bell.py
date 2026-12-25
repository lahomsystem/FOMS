"""종 알림을 읽는다."""

from __future__ import annotations

import datetime as dt_mod
from collections.abc import Iterable
from typing import Any

from sqlalchemy import func

from foms.services.erp_display import _ensure_dict
from foms.services.production.floor_alarm_text import (
    LIKE_ESCAPE as FLOOR_LIKE_ESCAPE,
)
from foms.services.production.floor_alarm_text import (
    LIKE_PATTERN as FLOOR_LIKE_PATTERN,
)
from models import Notification, NotificationUserState, Order

#: 끊긴 동안 왔으면 다시 띄우는 확인창 알림. 도면 수정 요청은 다시 띄우지 않는다.
INTERRUPT_TYPES = ("MEASURE_SAME_DAY_ADDED",)


def owner_state(db, notification_id, user_id):
    """(notification_id, user_id) owner state row 조회. 없으면 None."""
    return (
        db.query(NotificationUserState)
        .filter(
            NotificationUserState.notification_id == notification_id,
            NotificationUserState.user_id == user_id,
        )
        .first()
    )


def listed_alerts(db: Any, user_id: Any, *, unread_only: bool, limit: int) -> list[Any]:
    """종 목록에 보일 (알림, 내 상태)를 새것부터. 보관한 것은 뺀다."""
    query = (
        db.query(Notification, NotificationUserState)
        .join(
            NotificationUserState,
            NotificationUserState.notification_id == Notification.id,
        )
        .filter(
            NotificationUserState.user_id == user_id,
            NotificationUserState.archived_at.is_(None),
        )
    )
    if unread_only:
        query = query.filter(NotificationUserState.read_at.is_(None))
    return query.order_by(Notification.created_at.desc()).limit(limit).all()


def unread_count(db: Any, user_id: Any) -> int:
    """읽지도 보관하지도 않은 알림 수. 종 숫자 · 목록 · 휴대폰이 모두 이 수를 쓴다."""
    count = (
        db.query(func.count(NotificationUserState.id))
        .filter(
            NotificationUserState.user_id == user_id,
            NotificationUserState.archived_at.is_(None),
            NotificationUserState.read_at.is_(None),
        )
        .scalar()
    )
    return int(count or 0)


def order_data_of(db: Any, notifications: Iterable[Notification]) -> dict[int, dict[str, Any]]:
    """알림들이 가리키는 주문의 상세 자료. 주문 번호로 찾는다."""
    order_ids = list({int(n.order_id) for n in notifications if n.order_id is not None})
    if not order_ids:
        return {}
    rows = db.query(Order.id, Order.structured_data).filter(Order.id.in_(order_ids)).all()  # perf-ok: 한 쪽에 보이는 알림의 주문만 읽는다
    return {int(order_id): _ensure_dict(data) for order_id, data in rows}


def orders_of(db: Any, notifications: Iterable[Notification]) -> dict[int, Order]:
    """알림들이 가리키는 주문. 주문 번호로 찾는다."""
    order_ids = {int(n.order_id) for n in notifications if n.order_id}
    if not order_ids:
        return {}
    return {order.id: order for order in db.query(Order).filter(Order.id.in_(order_ids)).all()}  # perf-ok: 몇 건만 읽은 알림의 주문만 읽는다


def waiting_interrupts(db: Any, user_id: Any, since: dt_mod.datetime, limit: int) -> list[Notification]:
    """``since`` 뒤에 왔는데 아직 확인하지 않은 확인창 알림을 오래된 것부터."""
    return _waiting(db, user_id, limit, Notification.notification_type.in_(INTERRUPT_TYPES), Notification.created_at >= since)


def waiting_urgent(db: Any, user_id: Any, since: dt_mod.datetime, limit: int, *, with_floor_alarms: bool) -> list[Notification]:
    """``since`` 뒤에 왔는데 아직 확인하지 않은 급한 알림을 오래된 것부터. 생산 현장 알람은 빼고 읽을 수 있다."""
    which = [Notification.is_urgent.is_(True), Notification.created_at >= since]
    if not with_floor_alarms:
        which.append(~Notification.notification_type.like(FLOOR_LIKE_PATTERN, escape=FLOOR_LIKE_ESCAPE))
    return _waiting(db, user_id, limit, *which)


def _waiting(db: Any, user_id: Any, limit: int, *which: Any) -> list[Notification]:
    return (
        db.query(Notification)
        .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
        .filter(
            NotificationUserState.user_id == user_id,
            NotificationUserState.ack_at.is_(None),
            NotificationUserState.archived_at.is_(None),
            *which,
        )
        .order_by(Notification.created_at.asc(), Notification.id.asc())
        .limit(limit)
        .all()
    )
