"""하우드 상담 새 글 알림 — 지방 하우드 주문 고객이 하우드 채널톡에 글을 남기면 ERP 알림을 띄운다.

지방 주문 중 하우드 브랜드 주문은 도면 · 계약서 알림톡이 하우드 카카오 채널로 나가서 고객 상담이 하우드 채널톡에
열린다. 라홈 CS 직원이 하우드 채널톡을 계속 들여다보지 않아도 되게, 그 상담방에 고객 글이 오면 CS팀 · 관리자
(지방 주문 누락 알림과 같은 받는 사람)에게 알림을 보낸다. 답장은 여전히 하우드 채널톡에서 한다.

보내는 조건(모두 맞아야 한다):

- 고객(user)이 쓴 상담(userChat) 글이다. 매니저 · 봇 글은 아니다.
- ``[문서 받기]`` 글(주문번호 + 확인코드)이 아니다 — 그 글은 링크 보내기 흐름이 따로 처리한다.
- 그 상담방이 주문과 이어져 있다: 그 주문에 ``SHARE_CONSULT_DELIVERED`` 기록이 있고 상담방이 같으며 상태가
  ``sent`` 또는 ``partial`` 이다.
- 이어진 주문이 활성 · 지방 · 하우드 브랜드 · 협력사 주문 아님.
- 같은 상담방은 마지막 알림 뒤 :data:`COOLDOWN` 안에는 다시 보내지 않는다. 기록은 새 표 없이 주문 이벤트
  ``HAUD_CONSULT_ALERTED`` 로 남기고, 동시에 온 웹훅 둘이 겹치지 않게 상담방 id 로 DB 잠금을 건다.

알림 글의 둘째 줄 ``[상담] <주소>`` 가 눌렀을 때 가는 채널톡 상담 주소다(알림 표에 주소 칸이 없어 글에서 읽는다 —
``cs_draft_link`` 와 같은 방식).
"""

from __future__ import annotations

import datetime as dt
import logging
import re
from dataclasses import dataclass
from typing import Any, Optional

from flask import has_app_context
from sqlalchemy import text
from sqlalchemy.orm import Session

from foms.services import kakao_alimtalk as ka
from foms.services.auth.partner_scope import is_partner_order
from foms.services.cs_agent.report import DESK_CHAT_URL
from foms.services.datetime_kst import now_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.notifications import push_sender
from foms.services.notifications.choice_catalog import users_who_turned_off
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.regional_missing_alert import eligible_recipient_ids
from foms.services.share_consult import _customer_name, is_customer_message, parse_consult_message
from models import Notification, NotificationEvent, NotificationEventType, NotificationRecipientSource
from models import NotificationUserState, Order, OrderEvent

__all__ = [
    "COOLDOWN", "EVENT_TYPE", "NOTIFICATION_TYPE", "TITLE", "HaudConsultAlert",
    "alert_after_user_chat", "build_haud_consult_alerts", "desk_link_from_message",
]

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE = "HAUD_CONSULT_MESSAGE"
EVENT_TYPE = "HAUD_CONSULT_ALERTED"
TITLE = "하우드 상담 새 글"
#: 같은 상담방에 다시 알리기까지 기다리는 시간.
COOLDOWN = dt.timedelta(minutes=30)
_DELIVERED_EVENT = "SHARE_CONSULT_DELIVERED"
_LINKED_STATUSES = ("sent", "partial")
#: 상담방에 이어진 주문 후보를 훑는 최대 개수(최근 것부터).
_LINKED_SCAN_LIMIT = 20
_DESK_LINE = re.compile(
    r"^\[상담\] (https://desk\.channel\.io/#/channels/[A-Za-z0-9_-]{1,64}/user_chats/[A-Za-z0-9_-]{1,64})$", re.M)


@dataclass(frozen=True)
class HaudConsultAlert:
    """커밋 후 보낼 알림 식별자와 문구."""

    user_id: int
    notification_id: int
    message: str
    desk_url: str

    def socket_payload(self) -> dict:
        """화면 쪽지가 쓰는 실시간 알림 데이터를 반환한다."""
        return {
            "notification_id": self.notification_id, "notification_type": NOTIFICATION_TYPE,
            # 화면 쪽지에는 첫 줄만 — 주소 줄은 [상담 열기] 단추가 연다.
            "title": TITLE, "message": self.message.split("\n", 1)[0], "notice": True,
            "deep_link_url": self.desk_url,
        }


def desk_link_from_message(message: Any) -> Optional[str]:
    """알림 글 속 채널톡 상담 주소 — 꼴이 아니면 ``None``."""
    found = _DESK_LINE.search(str(message or ""))
    return found.group(1) if found else None


def _lock_chat(db: Session, user_chat_id: str) -> None:
    """같은 상담방의 웹훅 둘이 동시에 알림을 만들지 못하게 잠근다(PostgreSQL 만 — 시험용 sqlite 는 건너뜀)."""
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
                   {"key": f"haud_consult_alert:{user_chat_id}"})


def _linked_order(db: Session, user_chat_id: str) -> Optional[Order]:
    """상담방에 이어진 주문 중 활성 · 지방 · 하우드 · 협력사 아님인 것(가장 최근)을 찾는다."""
    rows = (
        db.query(OrderEvent.order_id, OrderEvent.payload)
        .filter(OrderEvent.event_type == _DELIVERED_EVENT,
                OrderEvent.payload["user_chat_id"].as_string() == user_chat_id)
        .order_by(OrderEvent.id.desc()).limit(_LINKED_SCAN_LIMIT).all()
    )
    order_ids = list(dict.fromkeys(
        oid for oid, payload in rows
        if isinstance(payload, dict) and payload.get("status") in _LINKED_STATUSES))
    for order_id in order_ids:
        order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).one_or_none()
        if order is None or not order.is_regional or is_partner_order(order):
            continue
        if ka.resolve_brand(order.structured_data or {}) == "HAUD":
            return order
    return None


def _recently_alerted(db: Session, user_chat_id: str, now: dt.datetime) -> bool:
    """이 상담방에 :data:`COOLDOWN` 안에 이미 알림을 보냈는가."""
    return db.query(OrderEvent.id).filter(
        OrderEvent.event_type == EVENT_TYPE,
        OrderEvent.created_at > now - COOLDOWN,
        OrderEvent.payload["user_chat_id"].as_string() == user_chat_id,
    ).first() is not None


def _make_notifications(db: Session, recipients: list[int], message: str) -> list[Notification]:
    """수신자마다 알림 · 읽음 상태 · 만든 기록을 한꺼번에 만든다(지방 주문 누락 알림과 같은 방식)."""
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
    return notes


def build_haud_consult_alerts(
    db: Session, payload: dict[str, Any], *, now: Optional[dt.datetime] = None,
) -> list[HaudConsultAlert]:
    """웹훅 본문이 알릴 글이면 알림 · 기록을 만들어 반환한다. 커밋은 호출자가 맡는다.

    Args:
        db: DB 세션.
        payload: 채널톡 웹훅 본문(``entity`` 가 메시지).
        now: 기준 시각(UTC naive, 시험 주입).

    Returns:
        수신자별 알림 목록 — 알릴 글이 아니거나 30분 안이면 빈 목록.
    """
    if not is_customer_message(payload):
        return []
    entity = payload["entity"]
    user_chat_id = str(entity.get("chatId") or "")
    channel_id = str(entity.get("channelId") or "")
    if not user_chat_id or not channel_id or parse_consult_message(str(entity.get("plainText") or "")):
        return []
    order = _linked_order(db, user_chat_id)
    if order is None:
        return []
    now = now or now_utc_naive()
    _lock_chat(db, user_chat_id)
    if _recently_alerted(db, user_chat_id, now):
        return []
    recipients = sorted(eligible_recipient_ids(db))
    # 관리자가 이 알림 줄을 꺼 둔 사람은 뺀다(choice_catalog — 설계서 2026-12-18 §6-2).
    turned_off = users_who_turned_off(db, recipients, NOTIFICATION_TYPE)
    recipients = [uid for uid in recipients if uid not in turned_off]
    if not recipients:
        return []
    desk_url = DESK_CHAT_URL.format(channel_id=channel_id, chat_id=user_chat_id)
    message = (f"주문 {order.id} {_customer_name(order)} 고객이 하우드 채널톡에 글을 남겼습니다\n"
               f"[상담] {desk_url}")
    notes = _make_notifications(db, recipients, message)
    db.add(OrderEvent(order_id=order.id, event_type=EVENT_TYPE, created_at=now,
                      payload={"user_chat_id": user_chat_id, "recipients": len(notes)}))
    return [HaudConsultAlert(note.target_user_id, note.id, message, desk_url) for note in notes]


def _deliver(db: Session, alerts: list[HaudConsultAlert]) -> None:
    """커밋 뒤 폰 푸시를 넣고, 앱 안에서 불렸을 때만 화면 쪽지를 보낸다. 실패는 기록만 하고 넘어간다.

    채널톡 웹훅은 앱을 띄우지 않는 RQ 워커에서 돈다 — 그곳엔 Socket.IO 가 없어 화면 쪽지를 건너뛰고,
    알림 종은 다음 숫자 확인(30초)에 저절로 맞는다. 폰 푸시는 워커에서도 나간다(상담 초안 알림과 같은 길).
    """
    for alert in alerts:
        try:
            queued = push_sender.enqueue_push_for_notification(alert.notification_id, db=db) or {}
            if not queued.get("enqueued", True):
                logger.info("[하우드 상담 알림] 푸시를 못 넣었다(알림 줄은 있다) notification_id=%s reason=%s",
                            alert.notification_id, queued.get("reason"))
        except Exception:  # noqa: BLE001 — 푸시 실패가 상담 처리를 깨면 안 된다. 알림은 DB 에 이미 있다.
            log_handled_exception(f"haud-consult-alert push notification_id={alert.notification_id}")
    if not has_app_context():
        return
    for alert in alerts:
        try:
            emit_erp_notification_to_users([alert.user_id], alert.socket_payload())
        except Exception:  # noqa: BLE001 — 위와 같은 까닭.
            log_handled_exception(f"haud-consult-alert realtime notification_id={alert.notification_id}")


def alert_after_user_chat(
    db: Session, payload: dict[str, Any], *, now: Optional[dt.datetime] = None,
) -> int:
    """고객 상담 글 처리 뒤에 부른다 — 알림을 만들어 커밋하고 폰 푸시 · 화면 쪽지를 보낸다. 어떤 실패도 삼킨다.

    기존 상담 처리(``handle_user_chat_message``)가 이미 커밋을 끝낸 뒤라 여기서 롤백해도 그쪽 결과는 그대로다.

    Returns:
        보낸 알림 수(실패하면 0).
    """
    try:
        alerts = build_haud_consult_alerts(db, payload, now=now)
        db.commit()
    except Exception:  # noqa: BLE001 — 알림 실패가 웹훅 처리 결과를 바꾸면 안 된다.
        db.rollback()
        log_handled_exception("haud-consult-alert build failed")
        return 0
    if alerts:
        try:
            _deliver(db, alerts)
        except Exception:  # noqa: BLE001 — 위와 같은 까닭.
            log_handled_exception("haud-consult-alert deliver failed")
    return len(alerts)
