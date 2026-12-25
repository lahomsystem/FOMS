"""도면 담당 지정에 쓸 주문과 사람을 읽고, 이벤트 줄과 감사 기록을 만든다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderEvent, User


def active_users(db: Session, user_ids: list[int]) -> list[User]:
    """번호가 ``user_ids`` 에 드는, 지금 쓰는 계정."""
    return db.query(User).filter(User.id.in_(user_ids), User.is_active == True).all()  # noqa: E712 — 칸과 견주는 SQL 이다 · perf-ok: 요청에 든 번호만 한 번에 읽는다


def orders_by_id(db: Session, order_ids: list[int]) -> list[Order]:
    """번호가 ``order_ids`` 에 드는 주문."""
    return db.query(Order).filter(Order.id.in_(order_ids)).all()  # perf-ok: 요청에 든 번호만 한 번에 읽는다


def order_by_id(db: Session, order_id: int) -> Order | None:
    """주문 하나. 잠그지 않는다."""
    return db.query(Order).filter(Order.id == order_id).first()


def add_assignee_event(db: Session, order_id: int, actor_id: int | None, details: dict[str, Any]) -> None:
    """도면 담당이 바뀌었다는 이벤트 줄을 더한다. ``details`` 는 무엇이 어떻게 바뀌었는지다."""
    db.add(OrderEvent(
        order_id=order_id,
        event_type='DRAWING_ASSIGNEE_SET',
        payload={
            'domain': 'DRAWING_DOMAIN',
            'action': 'DRAWING_ASSIGNEE_SET',
            'target': 'assignments.drawing_assignee_user_ids',
            **details,
        },
        created_by_user_id=actor_id,
    ))


def _audit_draftsman_assign(
    order: Order, assignee_user_ids: list[int], actor_user_id: int | None, *, bulk: bool = False,
) -> None:
    """도면 담당을 지정했다는 감사 기록을 남긴다. 저장(commit)은 부른 쪽이 한다.

    ``bulk`` 는 여러 주문을 한꺼번에 지정했다는 뜻이고, 기록 글에 '(일괄)' 이 붙는다.
    """
    context = order_audit_context(order)
    ids = [int(uid) for uid in (assignee_user_ids or [])]
    log_access(
        describe_order_action(
            order_id=order.id, action="DRAFTSMAN_ASSIGNED",
            note=(f"{len(ids)}명 배정" + (" (일괄)" if bulk else "")), **context,
        ),
        actor_user_id,
        auto_commit=False,
        action="DRAFTSMAN_ASSIGNED", target_type="order", target_id=int(order.id),
        detail={"assignee_user_ids": ids, "bulk": bool(bulk), **context},
    )
