"""색 칸을 줄 영업팀 사람과, 당일 실측 알림을 보낸 주문을 DB 에서 읽는다."""

from __future__ import annotations

import datetime as _dt
from typing import Any, Iterable

from foms.areas.measure.schemas.color_slots import build_manager_color_slots
from foms.persistence.main.models import User
from foms.services.datetime_kst import format_datetime_kst
from foms.services.notifications.measure_same_day_payload import NOTIFICATION_TYPE
from models import Notification


def load_manager_color_slots(db) -> dict:
    """활성 사용자 ``(id, name, team)`` 을 한 번 읽어 칸 표를 만든다(요청당 1쿼리)."""
    rows = (
        db.query(User.id, User.name, User.team)
        .filter(User.is_active.is_(True))
        .order_by(User.id.asc())
        .all()
    )
    return build_manager_color_slots(rows)


#: KST = UTC+9 (서머타임 없음). Notification.created_at 은 naive UTC.
_KST_OFFSET = _dt.timedelta(hours=9)


def load_same_day_marks(db: Any, order_ids: Iterable[int], date_iso: str) -> dict[int, dict[str, str]]:
    """``date_iso`` 에 긴급 추가된 주문 → ``{"at": "HH:MM", "by": 추가한 사람}``.

    Args:
        db: SQLAlchemy 세션.
        order_ids: 목록에 보이는 주문 id.
        date_iso: 보는 날짜 ``YYYY-MM-DD``(KST). 잘못된 값이면 빈 dict.

    Returns:
        주문 id → 표시용 dict. 같은 주문에 여러 건이면 가장 이른 것.
    """
    ids = sorted({int(i) for i in order_ids if i})
    if not ids:
        return {}
    try:
        day = _dt.datetime.strptime(str(date_iso or ""), "%Y-%m-%d")
    except ValueError:
        return {}
    start_utc = day - _KST_OFFSET
    rows = (
        db.query(Notification.order_id, Notification.created_at, Notification.created_by_name)
        .filter(
            Notification.notification_type == NOTIFICATION_TYPE,
            Notification.order_id.in_(ids),
            Notification.created_at >= start_utc,
            Notification.created_at < start_utc + _dt.timedelta(days=1),
        )
        .order_by(Notification.created_at.asc())
        .all()
    )
    marks: dict[int, dict[str, str]] = {}
    for order_id, created_at, created_by in rows:
        if order_id in marks:
            continue
        marks[int(order_id)] = {
            "at": format_datetime_kst(created_at, "%H:%M") or "",
            "by": str(created_by or "").strip(),
        }
    return marks
