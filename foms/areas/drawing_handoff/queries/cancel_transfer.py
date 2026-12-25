"""전달 취소에 쓸 첨부 줄을 읽고, 감사 기록 · 이벤트 · 알림 줄을 만든다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.core.auth import log_access
from foms.core.notify import fan_out_new_notification
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.files.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.sidefx_outbox import enqueue_side_effect
from models import Notification, Order, OrderAttachment, OrderEvent


def attachments_by_key(db: Session, order_id: int, keys: set[str]) -> list[OrderAttachment]:
    """이 주문의 첨부 가운데 파일 이름표(key)가 ``keys`` 에 드는 줄."""
    if not keys:
        return []
    return db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.storage_key.in_(sorted(keys)),
    ).all()


def add_cancel_log(
    order: Order, order_id: int, actor_id: int | None, *, status: str, deleted: int, restored: int, cleaned: bool,
) -> None:
    """전달을 취소했다는 감사 기록을 더한다. 저장(commit)은 부른 쪽이 한다."""
    context = order_audit_context(order)
    log_access(
        describe_order_action(
            order_id=order_id, action="DRAWING_DELIVERY_CANCELED", note=f"{status} 복귀", **context),
        actor_id,
        auto_commit=False,
        action="DRAWING_DELIVERY_CANCELED", target_type="order", target_id=int(order_id),
        detail={"restore_status": status, "deleted_files": deleted, "restored_files": restored,
                "history_cleaned": cleaned, **context},
    )


def reserve_file_removal(db: Session, order_id: int, actor_id: int | None, status: str, keys: set[str]) -> None:
    """거둬들인 파일을 7일 뒤에 지우도록 예약한다. 지울 파일이 없으면 아무것도 남기지 않는다.

    여기서 파일을 바로 지우지 않는다. 예약은 이벤트 줄에 매달려 있어 저장이 되감기면 함께 사라진다.
    일주일 안에 파일을 다시 쓰면 지우는 쪽이 건너뛴다.
    """
    if not keys:
        return
    now = now_utc_naive()
    event = OrderEvent(
        order_id=order_id,
        event_type='DRAWING_TRANSFER_CANCELLED',
        payload={'action': 'CANCEL_TRANSFER', 'restore_status': status, 'deleted_keys': sorted(keys)},
        created_by_user_id=actor_id,
    )
    db.add(event)
    db.flush()
    for object_key in sorted(keys):
        enqueue_side_effect(
            db,
            source_domain='ORDER_EVENT',
            source_id=event.id,
            effect_type='STORAGE_DELETE',
            payload={'object_key': object_key, 'order_id': order_id},
            dedupe_key=f'drawing_cancel:{order_id}:{object_key}',
            available_at=now + ATTACHMENT_PURGE_GRACE,
            now=now,
        )


def add_cancel_notice(
    db: Session, order_id: int, target: tuple[str | None, str | None, str | None], message: str, *,
    actor_id: int | None, actor_name: str,
) -> Notification:
    """전달 취소 알림 줄을 만들고 받을 사람을 붙인다. ``target`` 은 (팀, 담당자 이름, 역할)이다."""
    team, manager_name, role = target
    notice = Notification(
        order_id=order_id,
        notification_type='DRAWING_TRANSFER_CANCELLED',
        target_team=team,
        target_manager_name=manager_name,
        target_role=role,
        title='도면 전달 취소',
        message=message,
        created_by_user_id=actor_id,
        created_by_name=actor_name,
        is_read=False,
    )
    db.add(notice)
    db.flush()
    fan_out_new_notification(db, notice, actor_user_id=actor_id)
    return notice
