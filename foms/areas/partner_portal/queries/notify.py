"""협력사 계정에 보내는 알림 — DB 읽고 쓰기."""

from __future__ import annotations

from sqlalchemy import func

from models import NotificationPushSubscription, User


def partner_staff_ids(db, org_id: int) -> list[int]:
    rows = db.query(User.id).filter(User.partner_org_id == org_id, User.is_active.is_(True)).order_by(User.id).all()
    return [r.id for r in rows]


def partner_push_device_counts(db) -> dict[int, int]:
    """협력사 직원별 알림 받는 기기 수(구독 해제 안 된 웹 푸시) — 관리자 협력사 화면용. 0대면 CS 가 전화."""
    rows = (
        db.query(NotificationPushSubscription.user_id, func.count(NotificationPushSubscription.id))
        .join(User, User.id == NotificationPushSubscription.user_id)
        .filter(User.partner_org_id.isnot(None), NotificationPushSubscription.revoked_at.is_(None))
        .group_by(NotificationPushSubscription.user_id)
        .all()
    )
    return {user_id: count for user_id, count in rows}
