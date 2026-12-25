"""종 알림 목록 · 안 읽은 수 · 바로 띄울 알림을 주는 주소."""

import datetime as dt_mod
import time
from typing import Any

from flask import g, jsonify, request, session
from sqlalchemy import func

from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.error_logging import log_handled_exception
from foms.services.notifications.badge_cache import BADGE_CACHE_TTL_SECONDS, _badge_cache
from foms.services.notifications.link_target import notification_target, viewer_flags
from foms.services.notifications.muted_teams import is_notification_muted, user_id_is_muted
from foms.services.notifications.open_path import mark_alert_entry
from foms.services.notifications.viewer_text import viewer_message
from foms.services.production.floor_alarm_text import (
    LIKE_ESCAPE as FLOOR_LIKE_ESCAPE,
    LIKE_PATTERN as FLOOR_LIKE_PATTERN,
)
from foms.services.production.part_access import is_part_admin
from models import Notification, NotificationUserState, Order, User


def _resolve_notification_deep_link(
    notification: Any, order_structured_data: Any, recipient: User | None = None, *,
    phone: bool = False, freelancer: bool = False,
) -> dict[str, Any]:
    """종 목록 한 줄의 누를 곳(네 칸). 계산은 ``link_target.notification_target`` 하나가 한다(조회 0)."""
    link = notification_target(
        notification, order_structured_data, recipient, phone=phone, freelancer=freelancer,
    ).as_api_dict()
    link["deep_link_url"] = mark_alert_entry(link["deep_link_url"])  # 협력사 거르기를 쉬게 하는 알림 표시
    return link


@login_required
def api_notifications_list():
    """현재 사용자의 알림 목록 조회(user_states 기준). unread_only, limit 지원."""
    try:
        db = get_db()
        user_id = session.get("user_id")
        user = getattr(g, "current_user", None)

        if not user:
            return jsonify({"success": False, "message": "사용자 정보를 찾을 수 없습니다."}), 404

        if is_notification_muted(user):  # 시공팀은 알림을 받지 않는다(muted_teams)
            return jsonify({"success": True, "notifications": [], "unread_count": 0})
        unread_only = request.args.get("unread_only", "false").lower() == "true"
        limit = int(request.args.get("limit", 20))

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

        query = query.order_by(Notification.created_at.desc()).limit(limit)
        rows = query.all()

        unread_count = (
            db.query(func.count(NotificationUserState.id))
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.archived_at.is_(None),
                NotificationUserState.read_at.is_(None),
            )
            .scalar()
            or 0
        )

        order_ids = list({int(n.order_id) for (n, _s) in rows if n.order_id is not None})
        order_map = {}
        if order_ids:
            order_rows = db.query(Order.id, Order.structured_data).filter(Order.id.in_(order_ids)).all()  # perf-ok: order_ids from paginated notifications
            for oid, sd in order_rows:
                order_map[int(oid)] = _ensure_dict(sd)

        phone, freelancer = viewer_flags(user, request)
        notif_payloads = []
        for n, state in rows:
            row = n.to_dict()
            row["message"] = viewer_message(n, user)
            # per-user 상태로 덮어쓰기: 공유 row 의 is_read/read_at 은 사용하지 않는다.
            row["is_read"] = state.read_at is not None
            row["read_at"] = format_datetime_kst(state.read_at)
            row["archived_at"] = format_datetime_kst(state.archived_at)
            row["ack_at"] = format_datetime_kst(state.ack_at)
            sd = order_map.get(n.order_id, {}) if n.order_id else {}
            deep = _resolve_notification_deep_link(n, sd, recipient=user, phone=phone, freelancer=freelancer)
            row.update(deep)
            notif_payloads.append(row)

        return jsonify({
            "success": True,
            "notifications": notif_payloads,
            "unread_count": int(unread_count),
        })
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
def api_notifications_badge():
    """알림 배지 카운트(미읽음 user_states 수). 사용자별 30초 캐시로 DB 부하 완화."""
    try:
        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"success": True, "count": 0})

        now_ts = time.time()
        cached = _badge_cache.get(user_id)
        if cached is not None and cached[1] > now_ts:
            return jsonify({"success": True, "count": cached[0]})

        db = get_db()
        if user_id_is_muted(db, user_id):
            return jsonify({"success": True, "count": 0})
        count = (
            db.query(func.count(NotificationUserState.id))
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.archived_at.is_(None),
                NotificationUserState.read_at.is_(None),
            )
            .scalar()
            or 0
        )
        count = int(count)
        _badge_cache[user_id] = (count, now_ts + BADGE_CACHE_TTL_SECONDS)
        return jsonify({"success": True, "count": count})
    except Exception:
        return jsonify({"success": True, "count": 0})


# 끊긴 동안 온 확인창(interrupt) 알림을 다시 띄우기 위한 재조회 대상 유형.
# 도면 수정 요청은 대상이 아니다(도면 확인창 동작 불변).
_PENDING_INTERRUPT_TYPES = ("MEASURE_SAME_DAY_ADDED",)
_PENDING_INTERRUPT_LIMIT = 5


@login_required
def api_notifications_pending_interrupts():
    """내(본인) 미확인 interrupt 알림 — 재연결·화면 복귀 때 확인창을 다시 띄운다.

    조건: 본인 state, ack·보관 안 됨, 오늘(KST 0시) 이후 생성, 오래된 것부터 최대 5건.
    화면 payload 는 socket emit 과 같은 빌더(`build_measure_same_day_payload`) 하나로 만든다.
    """
    try:
        from foms.services.datetime_kst import get_today_kst, to_utc_naive
        from foms.services.notifications.measure_same_day import (
            build_measure_same_day_payload,
        )
        from foms.services.order_date_sync import collect_order_schedule_date_specs

        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"success": True, "data": {"items": []}, "error": None})

        today_start_utc = to_utc_naive(
            dt_mod.datetime.combine(get_today_kst(), dt_mod.time.min),
            assume_utc_if_naive=False,
        )
        db = get_db()
        if user_id_is_muted(db, user_id):
            return jsonify({"success": True, "data": {"items": []}, "error": None})
        notifications = (
            db.query(Notification)
            .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.ack_at.is_(None),
                NotificationUserState.archived_at.is_(None),
                Notification.notification_type.in_(_PENDING_INTERRUPT_TYPES),
                Notification.created_at >= today_start_utc,
            )
            .order_by(Notification.created_at.asc(), Notification.id.asc())
            .limit(_PENDING_INTERRUPT_LIMIT * 4)  # 아래에서 지난 주문을 거른 뒤 5건으로 자른다
            .all()
        )
        order_ids = {int(n.order_id) for n in notifications if n.order_id}
        orders_by_id = {}
        if order_ids:
            orders_by_id = {
                o.id: o for o in db.query(Order).filter(Order.id.in_(order_ids)).all()
            }

        today_iso = get_today_kst().isoformat()

        def _still_today(order) -> bool:
            # 삭제·취소됐거나 실측일에서 오늘이 빠진 주문은 다시 띄우지 않는다.
            if getattr(order, "deleted_at", None):
                return False
            if str(getattr(order, "status", "") or "").upper() in ("DELETED", "CANCELLED"):
                return False
            return any(
                spec.get("kind") == "measurement" and str(spec.get("date") or "") == today_iso
                for spec in collect_order_schedule_date_specs(order)
            )

        items = []
        for n in notifications:
            order = orders_by_id.get(n.order_id)
            if order is None or not _still_today(order):
                continue
            items.append(
                build_measure_same_day_payload(
                    order,
                    notification_id=n.id,
                    added_by=n.created_by_name or "",
                    added_at=n.created_at,
                )
            )
            if len(items) >= _PENDING_INTERRUPT_LIMIT:
                break
        return jsonify({"success": True, "data": {"items": items}, "error": None})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500


# 끊긴 동안·창이 닫힌 동안 온 긴급(is_urgent) 알림을 다시 띄우기 위한 재조회 범위.
_PENDING_URGENT_LIMIT = 5
_PENDING_URGENT_WINDOW = dt_mod.timedelta(hours=24)


@login_required
def api_notifications_pending_urgent():
    """내(본인) 미확인 긴급 알림 — 재연결·화면 복귀·PC 팝업 클릭 때 빨간 창을 다시 띄운다.

    조건: 본인 state, ack·보관 안 됨, ``is_urgent``, 최근 24시간, 오래된 것부터 최대 5건.
    """
    try:
        user_id = session.get("user_id")
        if user_id is None:
            return jsonify({"success": True, "data": {"items": []}, "error": None})

        since = now_utc_naive() - _PENDING_URGENT_WINDOW
        db = get_db()
        if user_id_is_muted(db, user_id):
            return jsonify({"success": True, "data": {"items": []}, "error": None})
        query = (
            db.query(Notification)
            .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
            .filter(
                NotificationUserState.user_id == user_id,
                NotificationUserState.ack_at.is_(None),
                NotificationUserState.archived_at.is_(None),
                Notification.is_urgent.is_(True),
                Notification.created_at >= since,
            )
        )
        if is_part_admin(getattr(g, "current_user", None)):  # 관리자는 생산 사이렌을 받지 않는다(사장님 2026-12-14) — 이미 받아 둔 것도 다시 띄우지 않는다
            query = query.filter(~Notification.notification_type.like(FLOOR_LIKE_PATTERN, escape=FLOOR_LIKE_ESCAPE))
        notifications = (
            query
            .order_by(Notification.created_at.asc(), Notification.id.asc())
            .limit(_PENDING_URGENT_LIMIT)
            .all()
        )
        items = [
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
        return jsonify({"success": True, "data": {"items": items}, "error": None})
    except Exception as e:
        log_handled_exception()
        return jsonify({"success": False, "data": None, "error": str(e)}), 500
