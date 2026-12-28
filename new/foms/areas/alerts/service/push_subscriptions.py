"""휴대폰 알림을 받을 기기를 저장하고 끊는다. 시험 알림을 보내고, 휴대폰에서 연 것을 적는다."""

from __future__ import annotations

import logging
from typing import Any

from foms.areas.alerts.queries.bell import owner_state
from foms.areas.alerts.queries.push import latest_active_subscription, subscription_at
from foms.areas.alerts.schemas.push_input import (
    apply_subscription_fields,
    endpoint_hash,
    read_event,
    validate_endpoint,
)
from foms.areas.notify.service.push_send import send_test_push
from foms.services.datetime_kst import now_utc_naive
from models import (
    NotificationDeliveryStatus,
    NotificationEvent,
    NotificationEventType,
    NotificationPushSubscription,
)

Answer = tuple[dict[str, Any], int]


def _refused(error: str, status: int) -> Answer:
    return {"success": False, "data": None, "error": error}, status


def save_subscription(db: Any, user_id: int | None, data: dict, log: logging.Logger) -> Answer:
    """이 기기로 알림을 받게 한다. 다른 사람이 쓰던 기기면 403 으로 답한다.

    받는 주소를 알면 누구나 그 기기로 알림을 보낼 수 있어서 기록에는 주소 대신 해시만 남긴다.
    """
    endpoint, err = validate_endpoint(data.get("endpoint"))
    if err:
        return _refused(err, 400)
    keys = data.get("keys") or {}
    existing = subscription_at(db, endpoint)
    if existing is not None and existing.user_id != user_id:
        log.warning(
            "push subscribe owner mismatch: endpoint_hash=%s requester=%s",
            endpoint_hash(endpoint),
            user_id,
        )
        return _refused("endpoint_owned_by_another_user", 403)
    sub = existing or NotificationPushSubscription(user_id=user_id, endpoint=endpoint)
    apply_subscription_fields(sub, keys, data, now_utc_naive())
    if existing is None:
        db.add(sub)
    db.commit()
    return {"success": True, "data": {"subscription_id": sub.id, "active": True}}, 200


def revoke_subscription(db: Any, user_id: int | None, data: dict) -> Answer:
    """이 기기로 알림을 그만 받는다. 내 기기가 아니면 404 로 답한다."""
    endpoint, err = validate_endpoint(data.get("endpoint"))
    if err:
        return _refused(err, 400)
    sub = subscription_at(db, endpoint)
    if sub is None or sub.user_id != user_id:
        return _refused("subscription_not_found", 404)
    if sub.revoked_at is None:
        sub.revoked_at = now_utc_naive()
    db.commit()
    return {"success": True, "data": {"revoked": True}}, 200


def send_test(db: Any, user_id: int | None, data: dict, *, by_admin: bool) -> Answer:
    """가장 나중에 켠 기기로 시험 알림을 보낸다. ``user_id`` 를 적어 남에게 보내는 것은 관리자만 할 수 있다."""
    target_id = user_id
    raw = data.get("user_id")
    if raw not in (None, ""):
        try:
            target_id = int(raw)
        except (TypeError, ValueError):
            return _refused("invalid_user_id", 400)
        if target_id != user_id and not by_admin:
            return _refused("forbidden_target_user", 403)
    sub = latest_active_subscription(db, target_id)
    if sub is None:
        return _refused("no_active_subscription", 404)
    result = send_test_push(sub.id)
    return {
        "success": True,
        "data": {"queued": False, "sent": bool(result.get("sent")), "reason": result.get("reason")},
    }, 200


def record_phone_event(db: Any, user_id: int | None, data: dict) -> Answer:
    """휴대폰에서 알림을 열거나 닫은 것을 적는다. 이미 확인하거나 끝낸 알림은 열어도 상태를 되돌리지 않는다."""
    notification_id, event, err = read_event(data)
    if err:
        return _refused(err, 400)
    state = owner_state(db, notification_id, user_id)
    if state is None:
        return _refused("notification_not_found", 404)
    now = now_utc_naive()
    opened = event == "opened"
    if opened:
        state.last_opened_at = now
        if state.last_delivery_status not in (NotificationDeliveryStatus.ACK, NotificationDeliveryStatus.RESOLVED):
            state.last_delivery_status = NotificationDeliveryStatus.OPENED
    db.add(
        NotificationEvent(
            notification_id=notification_id,
            user_state_id=state.id,
            recipient_user_id=user_id,
            event_type=NotificationEventType.OPENED if opened else NotificationEventType.CLOSED,
            channel="webpush",
        )
    )
    db.commit()
    return {"success": True, "data": {"recorded": event}}, 200
