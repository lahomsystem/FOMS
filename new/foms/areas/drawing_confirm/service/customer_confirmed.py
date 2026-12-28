"""고객이 도면을 확인했다고 도면팀에 알린다."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.notice_rows import customer_name, send_notice_rows
from foms.areas.drawing_confirm.queries.receipt import add_receipt_notices
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from models import Notification, Order

NOTIFICATION_TYPE = "DRAWING_CUSTOMER_CONFIRMED"
_TITLE = "고객컨펌 완료"


def build_message(customer: str, actor_name: str) -> str:
    """알림 본문 — "고객명 — 고객컨펌이 끝났어요. 최종 도면을 올리고 생산으로 넘겨 주세요. (누른 사람)"."""
    who = f" ({actor_name})" if actor_name else ""
    head = f"{customer} — " if customer else ""
    return f"{head}고객컨펌이 끝났어요. 최종 도면을 올리고 생산으로 넘겨 주세요.{who}"


def apply_drawing_customer_confirmed_alert(
    db: Session, order: Order, *, actor_user_id: int | None, actor_name: str,
) -> list[Notification]:
    """도면 담당자에게 갈 알림 줄을 만든다. 저장(commit)은 부른 쪽이 한다.

    누른 사람은 받는 사람에서 뺀다. 남는 담당자가 없으면 도면팀 전체가 받는다.
    """
    assignees = [uid for uid in get_assignee_ids(order, "DRAWING_DOMAIN") if uid != actor_user_id]
    return add_receipt_notices(
        db, order.id, dict.fromkeys(assignees), kind=NOTIFICATION_TYPE, title=_TITLE,
        message=build_message(customer_name(order), actor_name), actor_id=actor_user_id, actor_name=actor_name)


def finalize_drawing_customer_confirmed_alert(
    db: Session, notifications: Iterable[Notification] | None, *,
    invalidate_badges: Callable[[set[int]], Any] | None = None,
) -> None:
    """저장(commit)한 알림 줄을 푸시 · 배지 · 실시간으로 내보낸다. 한 줄이 실패해도 나머지는 보낸다."""
    send_notice_rows(db, notifications, NOTIFICATION_TYPE, invalidate_badges=invalidate_badges)
