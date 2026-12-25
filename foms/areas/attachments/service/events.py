"""첨부가 바뀐 것을 주문 기록과 감사 기록에 남기고 현황판 캐시를 비운다."""

from typing import Any, Optional

from flask import has_request_context, session

from foms.core.auth import get_user_by_id, log_access
from foms.core.cache import ATTACHMENT_DASHBOARD_FAMILIES, invalidate_dashboard_families
from foms.core.clock import now_utc_naive
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderAttachment, OrderEvent

#: 첨부 수명주기 이벤트 타입(라벨은 foms/services/order_event_display.py 소유).
ATTACHMENT_ADDED = "ATTACHMENT_ADDED"
ATTACHMENT_DELETED = "ATTACHMENT_DELETED"
ATTACHMENT_META_UPDATED = "ATTACHMENT_META_UPDATED"
ATTACHMENT_RESTORED = "ATTACHMENT_RESTORED"

#: SIDEFX outbox effect_type(공용 handler: foms/services/storage_delete_handler.py).
STORAGE_DELETE = "STORAGE_DELETE"


def _current_user():
    """Load the logged-in user from session."""
    current_user_id = session.get("user_id")
    return get_user_by_id(current_user_id) if current_user_id else None


def _actor_user_id() -> Optional[int]:
    """이벤트 actor(로그인 사용자 id). 요청 밖(스크립트/워커)에서는 None."""
    if not has_request_context():
        return None
    return session.get("user_id")


def emit_attachment_event(
    db: Any,
    attachment: OrderAttachment,
    event_type: str,
    *,
    extra: Optional[dict] = None,
) -> OrderEvent:
    """첨부 수명주기 :class:`~models.OrderEvent` 1건을 남기고 id 를 확보한다.

    Args:
        db: 호출자가 소유한 세션(커밋 미수행 — flush 만 한다).
        attachment: 대상 첨부(신규 업로드면 이 함수의 flush 로 id 가 채워진다).
        event_type: ``ATTACHMENT_ADDED``/``DELETED``/``META_UPDATED``/``RESTORED``.
        extra: payload 에 덧붙일 키(예: item_index from/to).

    Returns:
        flush 되어 ``id`` 가 채워진 :class:`~models.OrderEvent`.
    """
    db.flush()  # 신규 첨부의 id 확보(payload·outbox FK source 가 id 를 요구한다)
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
        created_by_user_id=_actor_user_id(),
        created_at=now_utc_naive(),
    )
    db.add(event)
    db.flush()
    _audit_attachment_event(db, attachment, event_type)
    return event


#: 첨부 수명주기 이벤트 → 감사 행위 코드. ``META_UPDATED`` 는 매핑하지 않는다 —
#: 항목 재배치는 ``order_events`` 로 충분하고 보안 원장까지 도배할 가치가 없다
#: (스펙 §3-3 "물어볼 수 있는 행위만 기록").
_ATTACHMENT_AUDIT_ACTIONS = {
    ATTACHMENT_ADDED: "FILE_UPLOADED",
    ATTACHMENT_DELETED: "FILE_DELETED",
    ATTACHMENT_RESTORED: "FILE_RESTORED",
}


def _audit_attachment_event(db: Any, attachment: OrderAttachment, event_type: str) -> None:
    """첨부 업로드/삭제/복구를 구조화 감사로 남긴다(AUDIT-LOG P4 C1).

    ``order_events`` 는 주문 타임라인이고 ``security_logs`` 는 "누가 무엇을 했는가"의
    원장이다. 파일은 사고 시 가장 먼저 묻는 대상이라 양쪽에 남긴다. 호출자의 트랜잭션에
    실으므로(``auto_commit=False``) 업로드가 롤백되면 감사 행도 함께 사라진다.

    :param db: 호출자가 소유한 세션.
    :param attachment: 대상 첨부.
    :param event_type: 첨부 수명주기 이벤트 타입.
    """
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
        _actor_user_id(),
        auto_commit=False,
        action=action, target_type="order", target_id=int(attachment.order_id),
        detail={"attachment_id": attachment.id, "filename": attachment.filename,
                "category": attachment.category, "storage_key": attachment.storage_key,
                **context},
    )


def _invalidate_attachment_caches() -> None:
    """첨부를 읽는 대시보드 family 캐시만 무효화한다(history 제외 — Tier B)."""

    invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
