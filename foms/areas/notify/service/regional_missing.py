"""지방 주문이 빠졌을 때 볼 사람에게 알린다."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from sqlalchemy import func, or_, text
from sqlalchemy.orm import Session

from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.recipients import broad_recipient_ids, team_condition
from foms.services.notifications.regional_missing_alert import NOTIFICATION_TYPE
from foms.services.orders.order_flag_permissions import ORDER_FLAG_ALLOWED_ROLES
from foms.services.orders.regional_missing_orders import MISSING_ORDERS_URL, find_missing_regional_orders
from models import (
    Notification,
    NotificationEvent,
    NotificationEventType,
    NotificationRecipientSource,
    NotificationUserState,
    SystemSetting,
    User,
)

STATE_KEY = "regional_missing_alert_state"
TITLE = "지방 주문 누락"


@dataclass(frozen=True)
class RegionalMissingAlert:
    """커밋 후 보낼 알림 식별자와 문구."""

    user_id: int
    notification_id: int
    message: str

    def socket_payload(self) -> dict:
        """기존 화면 쪽지가 사용하는 실시간 알림 데이터를 반환한다."""
        return {
            "notification_id": self.notification_id, "notification_type": NOTIFICATION_TYPE,
            "title": TITLE, "message": self.message, "notice": True, "deep_link_url": MISSING_ORDERS_URL,
        }


def _lock_state(db: Session) -> SystemSetting | None:
    """상태 행과 아직 행이 없는 첫 실행을 같은 트랜잭션에서 직렬화한다."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": STATE_KEY})
    return db.get(SystemSetting, STATE_KEY, populate_existing=True, with_for_update=True)


def eligible_recipient_ids(db: Session) -> set[int]:
    """활성 내부 CS·관리자 중 기존 주문 수정 권한 범위에 속한 사람을 반환한다."""
    role = func.upper(User.role)
    return broad_recipient_ids(
        db, role.in_(("ADMIN", "STAFF", "MANAGER")),
        or_(role.in_(ORDER_FLAG_ALLOWED_ROLES), team_condition("CS")),
    )


def _make_notifications(db: Session, recipients: list[int], count: int) -> list[RegionalMissingAlert]:
    """명시적으로 정해진 수신자들의 알림·상태·감사 기록을 일괄 생성한다."""
    # 관리자가 이 알림 줄을 꺼 둔 사람은 뺀다(choice_catalog — 설계서 2026-12-18 §6-2). 받은 기록에는 남아 다시 묻지 않는다.
    turned_off = users_who_turned_off(db, recipients, NOTIFICATION_TYPE)
    recipients = [uid for uid in recipients if uid not in turned_off]
    if not recipients:
        return []
    message = f"지방 대시보드에 빠진 주문이 {count}건 있습니다"
    notes = [Notification(
        notification_type=NOTIFICATION_TYPE, target_type="USER", target_user_id=uid,
        title=TITLE, message=message, created_by_name="FOMS",
    ) for uid in recipients]
    db.add_all(notes)
    db.flush()
    states = [NotificationUserState(
        notification_id=note.id, user_id=note.target_user_id,
        recipient_source=NotificationRecipientSource.TARGET_USER,
    ) for note in notes]
    db.add_all(states)
    db.flush()
    db.add_all(NotificationEvent(
        notification_id=state.notification_id, user_state_id=state.id,
        recipient_user_id=state.user_id, event_type=NotificationEventType.CREATED,
    ) for state in states)
    return [RegionalMissingAlert(note.target_user_id, note.id, message) for note in notes]


def preview_regional_missing_alerts(db: Session, *, now: dt.datetime | None = None) -> dict[str, int]:
    """상태나 알림을 쓰지 않고 누락·수신 대상 건수를 반환한다."""
    result = find_missing_regional_orders(db, now=now)
    return {
        "missing": len(result.orders), "unknown_registration": result.unknown_registration,
        "eligible_recipients": len(eligible_recipient_ids(db)) if result.orders else 0,
    }


def sweep_regional_missing_alerts(
    db: Session, *, now: dt.datetime | None = None,
) -> tuple[dict[str, int], list[RegionalMissingAlert]]:
    """누락 판정과 수신자별 중복 방지를 한 트랜잭션에서 처리한다. 커밋은 호출자가 맡는다."""
    state = _lock_state(db)
    previously_sent = dict(state.setting_value or {}) if state is not None else {}
    result = find_missing_regional_orders(db, now=now)
    recipient_ids = eligible_recipient_ids(db) if result.orders else set()
    missing_ids = [order.order_id for order in result.orders]
    # 해결된 주문은 자연스럽게 빠진다. 기존 수신자의 기록은 동일한 누락 동안 유지한다.
    sent = {str(oid): set(previously_sent.get(str(oid), ())) for oid in missing_ids}
    recipients = sorted({uid for recorded in sent.values() for uid in recipient_ids - recorded})
    deliveries = _make_notifications(db, recipients, len(missing_ids))
    next_value = {oid: sorted(recorded | recipient_ids) for oid, recorded in sent.items()}
    if next_value != previously_sent:
        if state is None:
            state = SystemSetting(setting_key=STATE_KEY, description="지방 주문 누락 알림 수신 기록")
            db.add(state)
        state.setting_value = next_value
    return {
        "missing": len(missing_ids), "unknown_registration": result.unknown_registration,
        "eligible_recipients": len(recipient_ids), "notifications": len(deliveries),
    }, deliveries
