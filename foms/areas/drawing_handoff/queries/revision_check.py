"""수정 반영 확인과 주문 바뀜 확인에 쓸 주문을 잠그고 읽고, 기록 줄을 만든다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.core.auth import log_access
from foms.core.order_doc import lock_order_row
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, SecurityLog


def lock_living_order(db: Session, order_id: int) -> Order | None:
    """주문을 잠그고 읽는다. 없거나 지운 주문이면 ``None``."""
    order = lock_order_row(db, order_id)
    gone = not order or order.status == "DELETED" or order.deleted_at is not None
    return None if gone else order


def add_check_log(db: Session, user_id: int | None, order_id: int, checked: bool) -> None:
    """수정 요청을 반영했다고(또는 아니라고) 누른 기록을 더한다."""
    db.add(SecurityLog(
        user_id=user_id,
        message=f"주문 #{order_id} 도면 수정요청 반영 체크 {'완료' if checked else '해제'}"
    ))


def add_change_ack_log(order: Order, order_id: int, user_id: int | None) -> None:
    """바뀐 주문을 확인했다는 감사 기록을 더한다. 저장(commit)은 부른 쪽이 한다."""
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order_id, action="DRAWING_CHANGE_ACKNOWLEDGED", **context),
        user_id,
        auto_commit=False,
        action="DRAWING_CHANGE_ACKNOWLEDGED", target_type="order", target_id=int(order_id), detail=context,
    )
