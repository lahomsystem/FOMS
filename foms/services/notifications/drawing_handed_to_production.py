"""생산으로 넘김 알림 — 영업 담당에게 "도면팀이 최종 도면을 올리고 생산으로 넘겼어요" (2026-12-15 주문 6385).

영업이 [고객컨펌 완료]를 누르면 단계는 고객컨펌(CONFIRM)에 머물고, 도면팀이 최종 도면을 올린 뒤 [생산으로 넘기기]를 누른다.
그 넘김이 성공하면 영업 담당이 알아야 한다(고객에게 생산 들어갔다고 말할 수 있게).

- 받는 사람: 영업 담당만(배정 표 → 없으면 ``assignments`` 담당 id → 그것도 없으면 담당 이름). 넘긴 사람 본인은 뺀다.
  생산팀에는 보내지 않는다(생산 첫 화면에 저절로 뜬다). 협력사 주문은 보내지 않는다.
- 앱 안 알림(``Notification``) 줄은 넘김과 **같은 트랜잭션**(:func:`apply_drawing_handed_to_production_alert`), 푸시 · 배지 ·
  실시간은 **커밋 뒤**(:func:`finalize_drawing_handed_to_production_alert`). 틀은 ``drawing_customer_confirmed`` 와 같다.
- 링크: 주문 상세(``link_target.open_target`` 기본값).
"""
from __future__ import annotations

import logging
from typing import Any, List

from foms.services.auth.partner_scope import is_partner_order
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import (
    fan_out_new_notification,
    manager_name_recipient_ids,
    resolve_recipients_for_notification,
)
from foms.services.orders.assignment import active_assignee_ids
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.manager_names import order_manager_label
from models import Notification

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE = "DRAWING_HANDED_TO_PRODUCTION"
_TITLE = "생산으로 넘어감"


def build_message(order_id: Any, customer: str) -> str:
    """알림 본문 — "#6385 반올림건축 — 도면팀이 최종 도면을 올리고 생산으로 넘겼어요."."""
    head = f"#{order_id} {customer}".strip() if customer else f"#{order_id}"
    return f"{head} — 도면팀이 최종 도면을 올리고 생산으로 넘겼어요."


def _customer_name(order: Any) -> str:
    name = str(getattr(order, "customer_name", None) or "").strip()
    if name:
        return name
    sd = getattr(order, "structured_data", None)
    parties = sd.get("parties") if isinstance(sd, dict) else None
    customer = parties.get("customer") if isinstance(parties, dict) else None
    return str(customer.get("name") or "").strip() if isinstance(customer, dict) else ""


def sales_recipient_ids(db: Any, order: Any, actor_user_id: int | None) -> list[int]:
    """받을 영업 담당 id(넘긴 본인 제외, 순서 유지). 담당 id 가 있으면 이름은 보지 않는다."""
    ids = active_assignee_ids(db, int(order.id), "SALES") or get_assignee_ids(order, "SALES_DOMAIN")
    if not ids:
        ids = sorted(manager_name_recipient_ids(db, order_manager_label(order.structured_data), order.id))
    return [uid for uid in dict.fromkeys(int(u) for u in ids) if uid != actor_user_id]


def apply_drawing_handed_to_production_alert(
    db: Any, order: Any, *, actor_user_id: int | None, actor_name: str,
) -> List[Notification]:
    """알림 줄과 받는 사람 칸을 호출자 트랜잭션에 만든다(커밋은 호출자). 만든 줄 목록을 돌려준다.

    실패해도 넘김을 막지 않게 호출자가 ``begin_nested`` + try 로 감싼다.

    :param db: 호출자 세션.
    :param order: 생산으로 넘긴 주문.
    :param actor_user_id: 넘긴 사람(받는 사람에서 뺀다).
    :param actor_name: 만든 사람 이름 칸.
    :return: 만든 :class:`~models.Notification` 줄 목록(받을 사람이 없으면 빈 목록).
    """
    if is_partner_order(order):
        return []
    recipients = sales_recipient_ids(db, order, actor_user_id)
    if not recipients:
        return []
    customer = _customer_name(order)
    message = build_message(order.id, customer)
    title = f"{_TITLE} — {customer}" if customer else _TITLE  # 종 목록 제목 '무슨 일 — 고객 이름'
    rows = [
        Notification(order_id=order.id, notification_type=NOTIFICATION_TYPE, title=title, message=message,
                     target_type="USER", target_user_id=uid, created_by_user_id=actor_user_id,
                     created_by_name=actor_name or None, is_read=False)
        for uid in recipients
    ]
    for row in rows:
        db.add(row)
    db.flush()
    for row in rows:
        fan_out_new_notification(db, row, actor_user_id=actor_user_id)
    return rows


def finalize_drawing_handed_to_production_alert(db: Any, notifications: List[Notification] | None, *,
                                                invalidate_badges: Any = None) -> None:
    """커밋 뒤: 푸시 · 배지 무효화 · 실시간. 줄마다 따로 감싸 한 줄이 실패해도 나머지는 보낸다.

    배지 캐시 지우기는 API 층 함수라 부르는 라우트가 ``invalidate_badges`` 로 넘긴다(서비스 → API 의존 금지).
    """
    for notif in notifications or []:
        try:
            enqueue_push_for_notification(notif.id, db=db)
            user_ids = {uid for uid, _source in resolve_recipients_for_notification(db, notif)}
            if invalidate_badges is not None:
                invalidate_badges(user_ids)
            emit_erp_notification_to_users(user_ids, {
                "notification_id": notif.id, "order_id": notif.order_id,
                "notification_type": NOTIFICATION_TYPE, "title": notif.title, "message": notif.message,
            })
        except Exception:  # noqa: BLE001 - 알림 실패는 넘김 결과와 무관
            logger.warning("[DRAWING_HANDED_TO_PRODUCTION] finalize failed (notification %s)",
                           getattr(notif, "id", None), exc_info=True)
