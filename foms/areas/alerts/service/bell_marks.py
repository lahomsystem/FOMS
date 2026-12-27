"""종 알림에 읽음 · 보관 · 확인을 적는다."""

from __future__ import annotations

import datetime as dt_mod
from dataclasses import dataclass
from typing import Any

from foms.areas.alerts.queries.bell import owner_state
from foms.areas.notify.service.badge import _invalidate_badge_cache
from foms.areas.notify.service.badge import record_event as _record_event
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_action
from foms.services.datetime_kst import now_utc_naive
from models import (
    Notification,
    NotificationDeliveryStatus,
    NotificationEventType,
    NotificationUserState,
)


@dataclass(frozen=True)
class Mark:
    """알림에 적는 표시 하나.

    Attributes:
        column: 때를 적을 칸. 비어 있을 때만 적는다.
        event: 알림 기록에 남길 이름.
        done: 한 건을 적은 뒤 화면에 보일 말.
        all_done: 모두 적은 뒤 화면에 보일 말. 앞에 몇 개인지 붙는다.
    """

    column: str
    event: str
    done: str
    all_done: str = ""


READ = Mark("read_at", NotificationEventType.READ, "알림을 읽음 처리했습니다.", "개 알림을 읽음 처리했습니다.")
ARCHIVE = Mark("archived_at", NotificationEventType.ARCHIVE, "알림을 보관했습니다.", "개 알림을 보관했습니다.")
ACK = Mark("ack_at", NotificationEventType.ACK, "긴급 알림을 확인했습니다.")


def mark_one(db: Any, notification_id: int, user_id: Any, mark: Mark) -> tuple[dict[str, Any], int]:
    """내 알림 하나에 표시한다. 이미 표시했으면 그대로 두고, 내 알림이 아니면 404 로 답한다."""
    state = owner_state(db, notification_id, user_id)
    if not state:
        return {"success": False, "message": "알림을 찾을 수 없습니다."}, 404
    if getattr(state, mark.column) is None:
        _stamp(db, state, user_id, mark)
    if mark is ARCHIVE:
        _log_archive(user_id, f"알림 #{notification_id}", int(notification_id), {"bulk": False})
    db.commit()
    _invalidate_badge_cache(user_id)
    return {"success": True, "message": mark.done}, 200


def _stamp(db: Any, state: NotificationUserState, user_id: Any, mark: Mark) -> None:
    now = now_utc_naive()
    setattr(state, mark.column, now)
    if mark is ACK:
        state.last_delivery_status = NotificationDeliveryStatus.ACK
    _record_event(
        db, state.notification_id, mark.event,
        user_state_id=state.id, actor_user_id=user_id, recipient_user_id=user_id,
    )
    if mark is READ:
        _read_own_alert(db, state.notification_id, user_id, now)


def _read_own_alert(db: Any, notification_id: int, user_id: Any, now: dt_mod.datetime) -> None:
    """나에게만 온 알림이면 알림 줄에도 읽음을 적는다. 함께 받은 알림에 적으면 남의 것까지 읽은 것이 된다."""
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if (
        notification is not None
        and notification.target_type == "USER"
        and notification.target_user_id == user_id
    ):
        notification.is_read = True
        notification.read_at = now
        notification.read_by_user_id = user_id


def mark_all(db: Any, user_id: Any, mark: Mark) -> tuple[dict[str, Any], int]:
    """아직 표시하지 않은 내 알림에 모두 표시한다. 기록은 가장 새 알림에 한 줄만 남긴다."""
    waiting = [NotificationUserState.user_id == user_id]
    if mark is READ:
        waiting.append(NotificationUserState.read_at.is_(None))
    waiting.append(NotificationUserState.archived_at.is_(None))
    newest = (
        db.query(NotificationUserState.notification_id)
        .filter(*waiting)
        .order_by(NotificationUserState.notification_id.desc())
        .first()
    )
    updated = (
        db.query(NotificationUserState)
        .filter(*waiting)
        .update({getattr(NotificationUserState, mark.column): now_utc_naive()}, synchronize_session=False)
    )
    counted = {"bulk": True, "count": int(updated)}
    if updated and newest is not None:
        _record_event(
            db, int(newest[0]), mark.event,
            actor_user_id=user_id, recipient_user_id=user_id, metadata=dict(counted),
        )
    if mark is ARCHIVE:
        _log_archive(user_id, "알림", None, counted, note=f"{updated}건 일괄")
    db.commit()
    _invalidate_badge_cache(user_id)
    return {"success": True, "message": f"{updated}{mark.all_done}", "count": updated}, 200


def _log_archive(user_id: Any, label: str, target_id: int | None, detail: dict[str, Any], **note: str) -> None:
    log_access(
        describe_action("NOTIFICATION_ARCHIVED", target_label=label, **note),
        user_id,
        auto_commit=False,
        action="NOTIFICATION_ARCHIVED", target_type="notification",
        target_id=target_id, detail=detail,
    )
