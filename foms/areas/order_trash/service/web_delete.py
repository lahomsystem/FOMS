"""PC 화면에서 주문을 휴지통으로 보낸다."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.order_trash.queries.orders import find_live_order
from foms.areas.order_trash.service.soft_delete import soft_delete_order
from foms.areas.order_trash.service.trash_rows import invalidate_dashboard_caches_after_delete
from foms.core.auth import get_user_by_id, log_access
from foms.services.notifications.production_change import (
    apply_production_change_alert,
    finalize_production_change_alert,
)
from foms.services.orders.change_reason import reason_label, record_action_reason
from models import Order

logger = logging.getLogger("foms.web.orders.trash")


def _tell_production(db: Session, order: Order, user_id: Any, user_name: str) -> tuple[Any, bool]:
    """생산팀에 취소 알림을 싣는다. ``(알림, 새로 만들었는지)`` 를 주고, 실패해도 삭제는 이어 간다."""
    try:
        return apply_production_change_alert(
            db, order, "cancelled", "", actor_user_id=user_id, actor_name=user_name)
    except Exception as exc:  # noqa: BLE001 — 알림을 못 실어도 주문은 지워져야 한다
        logger.warning("production change alert (delete) failed: %s", exc, exc_info=True)
        return None, False


def _finish_alert(db: Session, alert: Any, is_new: bool) -> None:
    """저장이 끝난 뒤 생산팀 알림을 마저 보낸다. 실패하면 기록만 남긴다."""
    try:
        finalize_production_change_alert(db, alert, created_new=is_new)
    except Exception as exc:  # noqa: BLE001 — 주문은 이미 지워졌으니 알림 때문에 실패로 답하지 않는다
        logger.warning("production change finalize (delete) failed: %s", exc, exc_info=True)


def send_to_trash(db: Session, order_id: int, user_id: Any, read_reason: Callable[[], tuple[str, str]]) -> bool:
    """주문을 휴지통으로 보내고 커밋한다. 없거나 이미 휴지통에 있으면 False 를 준다.

    고른 이유 ``(코드, 적은 글)`` 는 주문을 지운 뒤에 읽는다. 이유가 비었거나 틀려도 삭제는 이어진다.
    """
    order = find_live_order(db, order_id)
    if not order:
        return False
    customer_name = order.customer_name
    user = get_user_by_id(user_id)
    user_name = user.name if user else "Unknown user"

    alert, alert_is_new = _tell_production(db, order, user_id, user_name)
    soft_delete_order(db, order_id=order_id, actor_user_id=user_id)
    change_set = str(uuid.uuid4())
    code, note = read_reason()
    reason_code, reason_note = record_action_reason(
        db, order_id=order_id, change_set_id=change_set, code=code, note=note, actor_user_id=user_id)
    db.commit()

    invalidate_dashboard_caches_after_delete("order_delete")
    _finish_alert(db, alert, alert_is_new)
    log_access(
        f"주문 #{order_id} ({customer_name}) 삭제 - 담당자: {user_name} · 사유: {reason_label(reason_code)}",
        user_id,
        action="ORDER_SOFT_DELETED", target_type="order", target_id=int(order_id),
        detail={"change_set": change_set, "reason_code": reason_code, "reason_note": reason_note},
    )
    return True
