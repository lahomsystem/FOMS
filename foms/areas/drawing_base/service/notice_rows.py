"""도면 알림 줄이 함께 쓰는 것. 알림에 적는 고객 이름과, 커밋 뒤에 내보내기."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from typing import Any

from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import resolve_recipients_for_notification
from models import Notification

logger = logging.getLogger(__name__)


def customer_name(order: Any) -> str:
    """주문의 고객 이름. 주문 칸이 비어 있으면 주문 문서에서 찾고, 거기도 없으면 빈 글자다."""
    name = str(getattr(order, "customer_name", None) or "").strip()
    if name:
        return name
    sd = getattr(order, "structured_data", None)
    parties = sd.get("parties") if isinstance(sd, dict) else None
    customer = parties.get("customer") if isinstance(parties, dict) else None
    return str(customer.get("name") or "").strip() if isinstance(customer, dict) else ""


def send_notice_rows(
    db: Any, notifications: Iterable[Notification] | None, notification_type: str,
    *, invalidate_badges: Callable[[set[int]], Any] | None = None,
) -> None:
    """커밋한 알림 줄을 푸시 · 배지 · 실시간으로 내보낸다.

    줄마다 따로 감싸, 한 줄이 실패해도 나머지는 보낸다. 배지 지우기는 주소 쪽 함수라 부르는 쪽이 넘긴다.
    """
    for notif in notifications or []:
        try:
            enqueue_push_for_notification(notif.id, db=db)
            user_ids = {uid for uid, _source in resolve_recipients_for_notification(db, notif)}
            if invalidate_badges is not None:
                invalidate_badges(user_ids)
            emit_erp_notification_to_users(user_ids, {
                "notification_id": notif.id, "order_id": notif.order_id,
                "notification_type": notification_type, "title": notif.title, "message": notif.message,
            })
        except Exception:  # noqa: BLE001 — 알림을 못 보내도 이미 저장한 일은 그대로다
            logger.warning("[%s] finalize failed (notification %s)", notification_type,
                           getattr(notif, "id", None), exc_info=True)
