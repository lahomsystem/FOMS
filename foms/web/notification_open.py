"""알림 여는 길 — ``GET /erp/notifications/<번호>/open``.

폰 알림 · 화면에 바로 뜨는 알림 창 · 긴급 창은 이 길 하나만 가리킨다. 누른 순간 받는 사람의 팀 · 폰인지를 보고
``link_target`` 이 정한 화면으로 넘긴다(302). 설계서 docs/specs/2026-12-17-notification-text-and-link_SPEC.md 3-1.

- 로그인한 사람이 그 알림을 받은 사람(``NotificationUserState`` 가 있음)이 아니면 대시보드로 보낸다.
- 열면 읽음으로 적는다(종 목록의 읽음 처리와 같은 순서).
- 넘길 곳은 서버가 만든 같은 사이트 경로뿐이다.
"""
from __future__ import annotations

from flask import Blueprint, g, redirect, request, session

from db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.erp_display import _ensure_dict
from foms.services.notifications.badge_cache import _invalidate_badge_cache, record_event as _record_event
from foms.services.notifications.link_target import DASHBOARD_URL, is_same_site_path, open_target, viewer_flags
from foms.services.notifications.open_path import mark_alert_entry
from foms.web.auth import login_required
from models import Notification, NotificationEventType, NotificationUserState, Order

notification_open_bp = Blueprint("notification_open", __name__)


def _mark_read(db, notification, state, user_id) -> None:
    """읽음 처리 — 종 목록의 ``api_notification_mark_read`` 와 같은 규칙(이미 읽었으면 그대로)."""
    if state.read_at is not None:
        return
    now = now_utc_naive()
    state.read_at = now
    _record_event(
        db, notification.id, NotificationEventType.READ,
        user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
    )
    # 호환 dual-write: USER 전용 소유 알림만 legacy 칸을 같이 적는다. 공유 줄은 건드리지 않는다.
    if notification.target_type == "USER" and notification.target_user_id == user_id:
        notification.is_read = True
        notification.read_at = now
        notification.read_by_user_id = user_id
    db.commit()
    _invalidate_badge_cache(user_id)


@notification_open_bp.route("/erp/notifications/<int:notification_id>/open", methods=["GET"])
@login_required
def open_notification(notification_id: int):
    """알림 하나를 열어 그 화면으로 넘긴다. 남의 알림 · 없는 알림이면 대시보드."""
    user = getattr(g, "current_user", None)
    user_id = session.get("user_id")
    db = get_db()
    row = (
        db.query(Notification, NotificationUserState)
        .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
        .filter(Notification.id == notification_id, NotificationUserState.user_id == user_id)
        .first()
    )
    if row is None or user is None:
        return redirect(DASHBOARD_URL)
    notification, state = row

    order_sd = None
    if notification.order_id:
        found = db.query(Order.structured_data).filter(Order.id == notification.order_id).first()
        order_sd = _ensure_dict(found[0]) if found else None

    # 주소를 먼저 정한다 — 읽음 적기의 commit 뒤에는 알림 줄을 다시 읽게 된다.
    phone, freelancer = viewer_flags(user, request)
    url = open_target(notification, order_sd, user, phone=phone, freelancer=freelancer).url
    url = mark_alert_entry(url) if is_same_site_path(url) else DASHBOARD_URL

    try:
        _mark_read(db, notification, state, user_id)
    except Exception:
        # 읽음 적기가 실패해도 화면은 연다(종 목록에서 다시 읽음 처리할 수 있다).
        db.rollback()
        log_handled_exception()
    return redirect(url)
