"""옛 알림에 사람마다 받는 줄을 채워 넣는다."""

from typing import Callable, Dict, Optional, Tuple

from foms.areas.notify.queries.recipients import ensure_user_states
from foms.areas.notify.service.recipients import resolve_recipients_for_notification
from models import (
    Notification,
    NotificationEvent,
    NotificationEventType,
    NotificationUserState,
)


def compute_read_and_ambiguous(
    notification, source_by_user: Dict[int, str]
) -> Tuple[Dict[int, object], bool]:
    """legacy read 보존 규칙을 적용해 (read_at_by_user, ambiguous) 를 계산.

    :param notification: `models.Notification`
    :param source_by_user: {user_id: recipient_source} — resolver 결과
    :return: (신규 state 에 적용할 {user_id: read_at}, ambiguous 여부)
    """
    read_at_by_user: Dict[int, object] = {}
    ambiguous = False
    if notification.is_read:
        reader = notification.read_by_user_id
        if reader is not None:
            if int(reader) in source_by_user:
                read_at_by_user[int(reader)] = notification.read_at or notification.created_at
            # reader 가 수신자가 아니면 read 확대 없이 무시(보수적).
        else:
            ambiguous = True
    return read_at_by_user, ambiguous


def has_ambiguous_event(db, notification_id: int) -> bool:
    """해당 notification 에 legacy_read_ambiguous event 가 이미 있는지 확인(중복 방지)."""
    row = (
        db.query(NotificationEvent.id)
        .filter(
            NotificationEvent.notification_id == notification_id,
            NotificationEvent.event_type == NotificationEventType.LEGACY_READ_AMBIGUOUS,
        )
        .first()
    )
    return row is not None


def _count_only(db, notification, source_by_user: Dict[int, str], ambiguous: bool) -> Dict[str, int]:
    """DB 에 넣지 않고 새로 생길 받는 줄과 이벤트 수만 센다."""
    existing = {
        int(uid)
        for (uid,) in db.query(NotificationUserState.user_id).filter(
            NotificationUserState.notification_id == notification.id
        )
    }
    states_created = sum(1 for uid in source_by_user if int(uid) not in existing)
    ambiguous_events = 1 if (ambiguous and not has_ambiguous_event(db, notification.id)) else 0
    return {'states_created': states_created, 'ambiguous_events': ambiguous_events}


def process_notification(db, notification, dry_run: bool = False) -> Dict[str, int]:
    """Notification 1건을 backfill. state 생성 + audit event 를 idempotent 하게 기록.

    :param db: SQLAlchemy 세션
    :param notification: `models.Notification`
    :param dry_run: True 면 계산만 하고 DB 에 추가하지 않는다.
    :return: {'states_created': N, 'ambiguous_events': N} 카운트
    """
    recipients = resolve_recipients_for_notification(db, notification)
    source_by_user = {uid: src for uid, src in recipients}
    read_at_by_user, ambiguous = compute_read_and_ambiguous(notification, source_by_user)

    if dry_run:
        return _count_only(db, notification, source_by_user, ambiguous)

    created = ensure_user_states(db, notification, source_by_user, read_at_by_user)
    for state in created:
        # 받는 줄의 만든 시각은 지금이 아니라 원래 알림의 시각이다. 돌리는 컴퓨터의 시간대가 서버와 다르면
        # 지금 시각을 넣었을 때 긴급 알림을 다시 울릴 때를 그 차이만큼 잘못 잡는다.
        state.created_at = notification.created_at
        state.updated_at = notification.created_at
        db.add(
            NotificationEvent(
                notification_id=notification.id,
                user_state_id=state.id,
                recipient_user_id=state.user_id,
                event_type=NotificationEventType.STATE_BACKFILLED,
            )
        )

    ambiguous_events = 0
    if ambiguous and not has_ambiguous_event(db, notification.id):
        db.add(
            NotificationEvent(
                notification_id=notification.id,
                event_type=NotificationEventType.LEGACY_READ_AMBIGUOUS,
                metadata_json={
                    'is_read': True,
                    'read_by_user_id': None,
                    'read_at': notification.read_at.isoformat() if notification.read_at else None,
                },
            )
        )
        ambiguous_events = 1

    db.flush()
    return {'states_created': len(created), 'ambiguous_events': ambiguous_events}


def run_backfill(
    db,
    chunk_size: int = 500,
    dry_run: bool = False,
    start_id: int = 0,
    progress: Optional[Callable[[int, Dict[str, int]], None]] = None,
) -> Dict[str, int]:
    """notification_id 오름차순으로 chunk 단위 backfill 실행.

    각 chunk 처리 후 commit(dry-run 이면 rollback)하고 `progress(last_id, totals)` 를
    호출한다. resume 은 `start_id`(마지막 처리 id) 로 재개한다.

    :param db: SQLAlchemy 세션
    :param chunk_size: chunk 당 처리할 notification 수 및 commit 단위
    :param dry_run: True 면 커밋하지 않고 계산만.
    :param start_id: 이 id 초과부터 처리(resume cursor).
    :param progress: chunk 완료 시 (last_id, totals) 콜백
    :return: {'scanned', 'states_created', 'ambiguous_events', 'last_id'}
    """

    totals = {'scanned': 0, 'states_created': 0, 'ambiguous_events': 0, 'last_id': start_id}
    last_id = start_id
    while True:
        batch = (
            db.query(Notification)
            .filter(Notification.id > last_id)
            .order_by(Notification.id.asc())
            .limit(chunk_size)
            .all()
        )
        if not batch:
            break
        for notification in batch:
            result = process_notification(db, notification, dry_run=dry_run)
            totals['scanned'] += 1
            totals['states_created'] += result['states_created']
            totals['ambiguous_events'] += result['ambiguous_events']
            last_id = notification.id
        if dry_run:
            db.rollback()
        else:
            db.commit()
        totals['last_id'] = last_id
        if progress is not None:
            progress(last_id, dict(totals))
    return totals
