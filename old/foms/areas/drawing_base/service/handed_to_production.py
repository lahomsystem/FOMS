"""도면이 생산으로 넘어갔다는 알림의 규칙."""

from __future__ import annotations

from typing import Any, List

from foms.areas.drawing_base.queries.notices import add_notices
from foms.areas.drawing_base.service.notice_rows import customer_name, send_notice_rows
from foms.services.auth.partner_scope import is_partner_order
from foms.services.notifications.recipients import (
    fan_out_new_notification,
    manager_name_recipient_ids,
)
from foms.services.orders.assignment import active_assignee_ids
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.manager_names import order_manager_label
from models import Notification

NOTIFICATION_TYPE = "DRAWING_HANDED_TO_PRODUCTION"
_TITLE = "생산으로 넘어감"


def build_message(order_id: Any, customer: str) -> str:
    """알림 본문 — "#1234 ○○건축 — 도면팀이 최종 도면을 올리고 생산으로 넘겼어요."."""
    head = f"#{order_id} {customer}".strip() if customer else f"#{order_id}"
    return f"{head} — 도면팀이 최종 도면을 올리고 생산으로 넘겼어요."


def sales_recipient_ids(db: Any, order: Any, actor_user_id: int | None) -> list[int]:
    """받을 영업 담당 id(넘긴 본인 제외, 순서 유지). 담당 id 가 있으면 이름은 보지 않는다."""
    ids = active_assignee_ids(db, int(order.id), "SALES") or get_assignee_ids(order, "SALES_DOMAIN")
    if not ids:
        ids = sorted(manager_name_recipient_ids(db, order_manager_label(order.structured_data), order.id))
    return [uid for uid in dict.fromkeys(int(u) for u in ids) if uid != actor_user_id]


def apply_drawing_handed_to_production_alert(
    db: Any, order: Any, *, actor_user_id: int | None, actor_name: str,
) -> List[Notification]:
    """알림 줄과 받는 사람 칸을 부르는 쪽 트랜잭션에 만든다(커밋은 부르는 쪽). 만든 줄 목록을 돌려준다.

    실패해도 넘김을 막지 않게 부르는 쪽이 ``begin_nested`` + try 로 감싼다.

    :param db: 부르는 쪽 세션.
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
    customer = customer_name(order)
    message = build_message(order.id, customer)
    title = f"{_TITLE} — {customer}" if customer else _TITLE  # 종 목록 제목 '무슨 일 — 고객 이름'
    rows = add_notices(db, [
        dict(order_id=order.id, notification_type=NOTIFICATION_TYPE, title=title, message=message,
             target_type="USER", target_user_id=uid, created_by_user_id=actor_user_id,
             created_by_name=actor_name or None, is_read=False)
        for uid in recipients
    ])
    for row in rows:
        fan_out_new_notification(db, row, actor_user_id=actor_user_id)
    return rows


def finalize_drawing_handed_to_production_alert(db: Any, notifications: List[Notification] | None, *,
                                                invalidate_badges: Any = None) -> None:
    """커밋 뒤: 푸시 · 배지 무효화 · 실시간. 줄마다 따로 감싸 한 줄이 실패해도 나머지는 보낸다.

    배지 캐시 지우기는 API 층 함수라 부르는 라우트가 ``invalidate_badges`` 로 넘긴다(서비스 → API 의존 금지).
    """
    send_notice_rows(db, notifications, NOTIFICATION_TYPE, invalidate_badges=invalidate_badges)
