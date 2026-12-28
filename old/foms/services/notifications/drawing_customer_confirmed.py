"""고객컨펌 완료 알림 — 도면팀에게 "최종 도면을 올리고 생산으로 넘겨 주세요" (2026-12-15 사장님 지시).

영업이 [고객컨펌 완료](``confirm-drawing-receipt``)를 누르면 단계는 고객컨펌(CONFIRM)에 머문다. 생산으로 넘기는 일은
도면팀이 최종 도면을 올린 뒤 직접 하므로, 영업이 확정한 순간 도면팀이 알아야 한다.

- 받는 사람: 도면 담당자(``assignments.drawing_assignee_user_ids`` — 누른 본인은 뺀다. 담당이 없으면 도면팀 전체).
  주문 담당 영업은 뺀다 — 본인이 눌렀기 때문이다.
- 앱 안 알림(``Notification``) 줄은 확정과 **같은 트랜잭션**(:func:`apply_drawing_customer_confirmed_alert`), 푸시 · 배지 ·
  실시간은 **커밋 뒤**(:func:`finalize_drawing_customer_confirmed_alert`). 채널톡 도면방 글은 보내지 않는다(앱 알림 + 푸시만).
- 링크: 도면 작업실 그 주문(``/erp/drawing-workbench/<id>``) — 푸시 쪽 ``link_target.open_target`` 가 정한다.
"""
from __future__ import annotations

import logging
from typing import Any, List

from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification, resolve_recipients_for_notification
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from models import Notification

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE = "DRAWING_CUSTOMER_CONFIRMED"
_TITLE = "고객컨펌 완료"


def build_message(customer: str, actor_name: str) -> str:
    """알림 본문 — "고객명 — 고객컨펌이 끝났어요. 최종 도면을 올리고 생산으로 넘겨 주세요. (누른 사람)"."""
    who = f" ({actor_name})" if actor_name else ""
    head = f"{customer} — " if customer else ""
    return f"{head}고객컨펌이 끝났어요. 최종 도면을 올리고 생산으로 넘겨 주세요.{who}"


def _customer_name(order: Any) -> str:
    name = str(getattr(order, "customer_name", None) or "").strip()
    if name:
        return name
    sd = getattr(order, "structured_data", None)
    parties = sd.get("parties") if isinstance(sd, dict) else None
    customer = parties.get("customer") if isinstance(parties, dict) else None
    return str(customer.get("name") or "").strip() if isinstance(customer, dict) else ""


def apply_drawing_customer_confirmed_alert(
    db: Any, order: Any, *, actor_user_id: int | None, actor_name: str,
) -> List[Notification]:
    """알림 줄과 받는 사람 칸을 호출자 트랜잭션에 만든다(커밋은 호출자). 만든 줄 목록을 돌려준다.

    받는 사람: 도면 담당자(누른 본인 제외 — 담당이 없으면 도면팀 전체). 실패해도 확정을 막지 않게 호출자가 try 로 감싼다.

    :param db: 호출자 세션.
    :param order: 확정한 주문.
    :param actor_user_id: 확정을 누른 사람(받는 사람에서 뺀다).
    :param actor_name: 본문 끝에 적을 누른 사람 이름.
    :return: 만든 :class:`~models.Notification` 줄 목록.
    """
    message = build_message(_customer_name(order), actor_name)
    common = dict(order_id=order.id, notification_type=NOTIFICATION_TYPE, title=_TITLE, message=message,
                  created_by_user_id=actor_user_id, created_by_name=actor_name or None, is_read=False)
    assignee_ids = [uid for uid in get_assignee_ids(order, "DRAWING_DOMAIN") if uid != actor_user_id]
    if assignee_ids:
        rows = [Notification(target_type="USER", target_user_id=uid, **common) for uid in dict.fromkeys(assignee_ids)]
    else:
        rows = [Notification(target_type="ORDER", target_team="DRAWING", **common)]

    for row in rows:
        db.add(row)
    db.flush()
    for row in rows:
        fan_out_new_notification(db, row, actor_user_id=actor_user_id)
    return rows


def finalize_drawing_customer_confirmed_alert(db: Any, notifications: List[Notification] | None, *,
                                              invalidate_badges: Any = None) -> None:
    """커밋 뒤: 푸시 · 배지 무효화 · 실시간. 줄마다 따로 감싸 한 줄이 실패해도 나머지는 보낸다.

    배지 캐시 지우기는 API 층 함수라 부르는 라우트가 ``invalidate_badges`` 로 넘긴다(서비스 → API 의존 금지).
    """
    if not notifications:
        return

    for notif in notifications:
        try:
            enqueue_push_for_notification(notif.id, db=db)
            user_ids = {uid for uid, _source in resolve_recipients_for_notification(db, notif)}
            if invalidate_badges is not None:
                invalidate_badges(user_ids)
            emit_erp_notification_to_users(user_ids, {
                "notification_id": notif.id, "order_id": notif.order_id,
                "notification_type": NOTIFICATION_TYPE, "title": notif.title, "message": notif.message,
            })
        except Exception:  # noqa: BLE001 - 알림 실패는 확정 결과와 무관
            logger.warning("[DRAWING_CUSTOMER_CONFIRMED] finalize failed (notification %s)",
                           getattr(notif, "id", None), exc_info=True)
