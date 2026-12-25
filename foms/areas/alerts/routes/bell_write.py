"""종 알림을 읽음 · 보관 · 확인으로 바꾸는 주소."""

from flask import jsonify, session

from foms.areas.alerts.queries.bell import _owner_state
from foms.areas.alerts.routes.guard import notification_write_guard
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.badge_cache import _invalidate_badge_cache, record_event as _record_event
from foms.web.auth import log_access
from models import Notification, NotificationDeliveryStatus, NotificationEventType, NotificationUserState


@login_required
@notification_write_guard
def api_notification_mark_read(notification_id):
    """알림 읽음 처리(owner state 기준). 없으면 404, 이미 읽음이면 no-op."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        state = _owner_state(db, notification_id, user_id)
        if not state:
            return jsonify({"success": False, "message": "알림을 찾을 수 없습니다."}), 404

        if state.read_at is None:
            now = now_utc_naive()
            state.read_at = now
            _record_event(
                db, notification_id, NotificationEventType.READ,
                user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
            )
            # 호환 dual-write: USER 전용 소유 알림만 legacy 필드 갱신. 공유 row 는 금지.
            notification = db.query(Notification).filter(Notification.id == notification_id).first()
            if (
                notification is not None
                and notification.target_type == "USER"
                and notification.target_user_id == user_id
            ):
                notification.is_read = True
                notification.read_at = now
                notification.read_by_user_id = user_id

        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": "알림을 읽음 처리했습니다."})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
@notification_write_guard
def api_notifications_mark_all_read():
    """현재 사용자의 미읽음·미보관 user_states 전체 읽음 처리."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        base_filter = (
            NotificationUserState.user_id == user_id,
            NotificationUserState.read_at.is_(None),
            NotificationUserState.archived_at.is_(None),
        )
        rep_nid = (
            db.query(NotificationUserState.notification_id)
            .filter(*base_filter)
            .order_by(NotificationUserState.notification_id.desc())
            .first()
        )
        now = now_utc_naive()
        updated = (
            db.query(NotificationUserState)
            .filter(*base_filter)
            .update({NotificationUserState.read_at: now}, synchronize_session=False)
        )
        if updated and rep_nid is not None:
            _record_event(
                db, int(rep_nid[0]), NotificationEventType.READ,
                actor_user_id=user_id, recipient_user_id=user_id,
                metadata={"bulk": True, "count": int(updated)},
            )

        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": f"{updated}개 알림을 읽음 처리했습니다.", "count": updated})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
@notification_write_guard
def api_notification_archive(notification_id):
    """알림 보관 처리(owner state 기준). 목록에서 제거된다."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        state = _owner_state(db, notification_id, user_id)
        if not state:
            return jsonify({"success": False, "message": "알림을 찾을 수 없습니다."}), 404

        if state.archived_at is None:
            state.archived_at = now_utc_naive()
            _record_event(
                db, notification_id, NotificationEventType.ARCHIVE,
                user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
            )

        log_access(
            describe_action("NOTIFICATION_ARCHIVED", target_label=f"알림 #{notification_id}"),
            user_id,
            auto_commit=False,
            action="NOTIFICATION_ARCHIVED", target_type="notification",
            target_id=int(notification_id), detail={"bulk": False},
        )
        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": "알림을 보관했습니다."})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
@notification_write_guard
def api_notifications_archive_all():
    """현재 사용자의 미보관 user_states 전체 보관 처리."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        base_filter = (
            NotificationUserState.user_id == user_id,
            NotificationUserState.archived_at.is_(None),
        )
        rep_nid = (
            db.query(NotificationUserState.notification_id)
            .filter(*base_filter)
            .order_by(NotificationUserState.notification_id.desc())
            .first()
        )
        now = now_utc_naive()
        updated = (
            db.query(NotificationUserState)
            .filter(*base_filter)
            .update({NotificationUserState.archived_at: now}, synchronize_session=False)
        )
        if updated and rep_nid is not None:
            _record_event(
                db, int(rep_nid[0]), NotificationEventType.ARCHIVE,
                actor_user_id=user_id, recipient_user_id=user_id,
                metadata={"bulk": True, "count": int(updated)},
            )

        log_access(
            describe_action("NOTIFICATION_ARCHIVED", target_label="알림", note=f"{updated}건 일괄"),
            user_id,
            auto_commit=False,
            action="NOTIFICATION_ARCHIVED", target_type="notification", target_id=None,
            detail={"bulk": True, "count": int(updated)},
        )
        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": f"{updated}개 알림을 보관했습니다.", "count": updated})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
@notification_write_guard
def api_notification_ack(notification_id):
    """긴급(P0) 알림 확인(ack) 처리(owner state 기준). read 와 독립, idempotent."""
    db = None
    try:
        db = get_db()
        user_id = session.get("user_id")

        state = _owner_state(db, notification_id, user_id)
        if not state:
            return jsonify({"success": False, "message": "알림을 찾을 수 없습니다."}), 404

        if state.ack_at is None:
            state.ack_at = now_utc_naive()
            state.last_delivery_status = NotificationDeliveryStatus.ACK
            _record_event(
                db, notification_id, NotificationEventType.ACK,
                user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
            )

        db.commit()
        _invalidate_badge_cache(user_id)
        return jsonify({"success": True, "message": "긴급 알림을 확인했습니다."})
    except Exception as e:
        if db is not None:
            db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
