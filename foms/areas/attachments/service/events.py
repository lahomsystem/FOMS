"""첨부가 바뀐 것을 주문 기록과 감사 기록에 남기고 현황판 캐시를 비운다."""

from typing import Any, Optional

from foms.core.auth import log_access
from foms.core.cache import ATTACHMENT_DASHBOARD_FAMILIES, invalidate_dashboard_families
from foms.core.clock import now_utc_naive
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderAttachment, OrderEvent

#: 주문 기록에 남기는 첨부 일의 종류. 화면에 보일 이름은 foms/services/order_event_display.py 에 있다.
ATTACHMENT_ADDED = "ATTACHMENT_ADDED"
ATTACHMENT_DELETED = "ATTACHMENT_DELETED"
ATTACHMENT_META_UPDATED = "ATTACHMENT_META_UPDATED"
ATTACHMENT_RESTORED = "ATTACHMENT_RESTORED"

#: 저장소 파일 지우기를 줄 세울 때 쓰는 일 이름.
STORAGE_DELETE = "STORAGE_DELETE"


def emit_attachment_event(
    db: Any,
    attachment: OrderAttachment,
    event_type: str,
    *,
    actor_id: Optional[int],
    extra: Optional[dict] = None,
) -> OrderEvent:
    """첨부에 생긴 일을 주문 기록에 한 줄 남긴다. 커밋은 하지 않는다.

    Args:
        db: 부르는 쪽의 세션.
        attachment: 그 첨부. 새로 올린 것이면 여기서 번호가 생긴다.
        event_type: 일의 종류(``ATTACHMENT_ADDED`` 등).
        actor_id: 그 일을 한 사람의 번호.
        extra: 기록에 덧붙일 것.
    """
    db.flush()  # 기록에 적을 첨부 번호를 먼저 받는다.
    payload = {
        "attachment_id": attachment.id,
        "storage_key": attachment.storage_key,
        "thumbnail_key": attachment.thumbnail_key,
        "filename": attachment.filename,
        "category": attachment.category,
    }
    if extra:
        payload.update(extra)
    event = OrderEvent(
        order_id=attachment.order_id,
        event_type=event_type,
        payload=payload,
        created_by_user_id=actor_id,
        created_at=now_utc_naive(),
    )
    db.add(event)
    db.flush()
    _audit_attachment_event(db, attachment, event_type, actor_id)
    return event


#: 감사 기록에도 남길 일과 거기서 쓰는 이름. 품목이나 차례만 바꾼 것은 주문 기록으로 충분해 넣지 않는다.
_ATTACHMENT_AUDIT_ACTIONS = {
    ATTACHMENT_ADDED: "FILE_UPLOADED",
    ATTACHMENT_DELETED: "FILE_DELETED",
    ATTACHMENT_RESTORED: "FILE_RESTORED",
}


def _audit_attachment_event(db: Any, attachment: OrderAttachment, event_type: str, actor_id: Optional[int]) -> None:
    """올리기 · 지우기 · 되살리기를 감사 기록에도 남긴다. 저장을 되돌리면 이 기록도 함께 사라진다."""
    action = _ATTACHMENT_AUDIT_ACTIONS.get(event_type)
    if not action:
        return
    order = db.get(Order, attachment.order_id)
    context = order_audit_context(order)
    log_access(
        describe_order_action(
            order_id=attachment.order_id, action=action,
            note=attachment.filename, **context,
        ),
        actor_id,
        auto_commit=False,
        action=action, target_type="order", target_id=int(attachment.order_id),
        detail={"attachment_id": attachment.id, "filename": attachment.filename,
                "category": attachment.category, "storage_key": attachment.storage_key,
                **context},
    )


def invalidate_attachment_caches() -> None:
    """첨부를 보여 주는 현황판의 캐시를 비운다."""
    invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
