"""확인하지 않은 급한 알림과 이미 재촉받은 사람을 DB 에서 찾는다."""

from __future__ import annotations

from typing import Any, List, Optional, Set

from sqlalchemy import func

from foms.areas.notify.schemas.escalation_rules import (
    _FLOOR_ALARM_LIKE,
    _TARGETS_META_KEY,
    _exempt_types,
)
from foms.areas.notify.schemas.types import DRAWING_DATE_CHANGED
from models import (
    Notification,
    NotificationEvent,
    NotificationEventType,
    NotificationUserState,
    User,
)


def _urgent_pending_query(db: Any):
    """긴급 & 미ack & 미resolved 인 (state, notification) 조인 쿼리(제외 유형 제거)."""
    query = (
        db.query(NotificationUserState, Notification)
        .join(Notification, Notification.id == NotificationUserState.notification_id)
        .filter(
            Notification.is_urgent == True,  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
            NotificationUserState.ack_at.is_(None),
            NotificationUserState.resolved_at.is_(None),
            # 생산 현장 알람은 늘 뺀다(환경 변수로 못 푼다) — 기계 앞이라 못 누른 알람마다 매니저 · 관리자 폰이 울리면 안 된다.
            ~Notification.notification_type.like(_FLOOR_ALARM_LIKE, escape=chr(92)),  # 칸은 NOT NULL
            Notification.notification_type != DRAWING_DATE_CHANGED,  # 도면팀 화면에만 띄우는 알림이라 윗사람에게 올리지 않는다
        )
    )
    exempt = _exempt_types()
    if exempt:
        query = query.filter(
            func.upper(func.coalesce(Notification.notification_type, "")).notin_(exempt)
        )
    return query


def _role_user_ids(db: Any, role: str, team: Optional[str]) -> List[int]:
    """지정 role 의 활성 사용자 id 목록(team 이 있으면 팀 일치로 좁힘)."""
    q = db.query(User.id).filter(User.role == role, User.is_active == True)  # noqa: E712 — SQL 조건이라 is True 로 쓸 수 없다
    if team:
        q = q.filter(func.upper(User.team) == team.strip().upper())
    return [int(r[0]) for r in q]


def _has_event(db: Any, user_state_id: int, event_type: str) -> bool:
    """해당 state 에 특정 이벤트가 이미 있는지(idempotent 판정)."""
    return (
        db.query(NotificationEvent.id)
        .filter(
            NotificationEvent.user_state_id == user_state_id,
            NotificationEvent.event_type == event_type,
        )
        .first()
        is not None
    )


def _already_notified_user_ids(db: Any, source_notification_id: int) -> Set[int]:
    """이 원본 알림 때문에 이미 에스컬레이션 알림을 받은 사용자 id(과거 스윕 포함)."""
    rows = (
        db.query(NotificationEvent.metadata_json)
        .filter(
            NotificationEvent.notification_id == int(source_notification_id),
            NotificationEvent.event_type.in_(
                [
                    NotificationEventType.ESCALATED,
                    NotificationEventType.OPERATOR_ESCALATED,
                ]
            ),
        )
        .all()
    )
    seen: Set[int] = set()
    for (metadata,) in rows:
        if not isinstance(metadata, dict):
            continue
        for uid in metadata.get(_TARGETS_META_KEY) or []:
            try:
                seen.add(int(uid))
            except (TypeError, ValueError):
                continue
    return seen
