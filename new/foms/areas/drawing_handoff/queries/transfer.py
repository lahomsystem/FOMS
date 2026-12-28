"""도면을 보낼 때 첨부 줄을 맞추고, 이벤트 · 알림 · 감사 기록 줄을 만든다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.core.auth import log_access
from foms.core.notify import fan_out_new_notification
from foms.services.audit_message_display import describe_order_action
from foms.services.common.table_version_counter import mark_tables_dirty
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.upload_ticket import _file_type as attachment_file_type
from models import Notification, Order, OrderAttachment, OrderEvent

#: 알림을 받을 쪽. (팀, 담당자 이름, 역할)
Target = tuple[str | None, str | None, str | None]


def find_order(db: Session, order_id: int) -> Order | None:
    """주문을 잠그지 않고 읽는다."""
    return db.query(Order).filter(Order.id == order_id).first()


def add_drawing_attachments(db: Session, order_id: int, actor_uid: int | None, files: list[dict[str, Any]]) -> None:
    """보낸 파일을 주문의 도면 첨부로 올린다. 첨부 줄이 있으면 갈래만 '도면'으로 바꾸고, 없으면 새로 만든다.

    마법사가 만든 그림에는 첨부 줄이 없어서, 여기서 만들지 않으면 주문의 '도면' 탭이 비어 보인다.
    """
    keys = [f['key'].strip() for f in files]
    if not keys:
        return
    # 한꺼번에 고치는 것은 세션이 모르니 표가 바뀌었다고 따로 알린다.
    mark_tables_dirty(db, 'order_attachments')
    rows = (OrderAttachment.order_id == order_id, OrderAttachment.storage_key.in_(keys))
    db.query(OrderAttachment).filter(*rows).update({OrderAttachment.category: 'drawing'}, synchronize_session=False)
    have = {row[0] for row in db.query(OrderAttachment.storage_key).filter(*rows).all()}
    for file, key in zip(files, keys):
        if key in have:
            continue
        name = (file.get('filename') or '').strip() or key.rsplit('/', 1)[-1]
        db.add(OrderAttachment(
            order_id=order_id, filename=name[:255], file_type=attachment_file_type(name), category='drawing',
            storage_key=key, file_size=0, user_id=actor_uid))
        have.add(key)


def add_hotfix_event(
    db: Session, order_id: int, user_id: int, *, before: str, mark: str, changed: dict[str, list[int]] | None,
    fix: dict[str, Any],
) -> None:
    """바로 최종 도면이 됐다는 이벤트를 더한다. 영업이 누른 고객컨펌 완료와 같은 꼴로 남긴다."""
    db.add(OrderEvent(
        order_id=order_id,
        event_type='DRAWING_STATUS_CHANGED',
        payload={
            'domain': 'DRAWING_DOMAIN',
            'action': 'DRAWING_STATUS_CHANGED',
            'target': 'drawing_status',
            'before': before,
            'after': 'CONFIRMED',
            'change_method': 'API',
            'source_screen': 'drawing_transfer',
            'reason': '도면팀 바로 반영(생산·시공 단계)',
            'auto_confirm': mark,
            'is_override': False,
            'override_reason': None,
            'changed': changed,
            **({'fix': fix} if any(fix.values()) else {}),
        },
        created_by_user_id=user_id,
    ))


def add_transfer_notice(
    db: Session, order_id: int, target: Target, *, title: str, message: str, facts: dict[str, Any] | None,
    user_id: int, user_name: str,
) -> Notification:
    """도면을 보냈다는 알림 줄을 만들고 받을 사람을 붙인다."""
    team, manager_name, role = target
    notice = Notification(
        order_id=order_id,
        notification_type='DRAWING_TRANSFERRED',
        target_team=team,
        target_manager_name=manager_name,
        target_role=role,
        title=title,
        facts=facts,
        message=message,
        created_by_user_id=user_id,
        created_by_name=user_name,
        is_read=False,
    )
    db.add(notice)
    db.flush()
    fan_out_new_notification(db, notice, actor_user_id=user_id)
    return notice


def add_transfer_log(
    db: Session, order: Order, order_id: int, user_id: int, *, note: str, target: Target, hotfix: bool,
    final_upload: bool, changed: dict[str, list[int]] | None,
) -> None:
    """도면을 보냈다는 감사 기록을 더한다. 저장(commit)은 부른 쪽이 한다."""
    context = order_audit_context(order)
    team, manager_name, role = target
    log_access(
        describe_order_action(order_id=order_id, action="DRAWING_DELIVERED", note=note or None, **context),
        user_id,
        auto_commit=False,
        action="DRAWING_DELIVERED", target_type="order", target_id=int(order_id),
        detail={"note": note or None, "target_team": team, "target_manager_name": manager_name, "target_role": role,
                "hotfix": hotfix, "final_upload": final_upload,
                **({"changed": changed} if changed is not None else {}), **context},
        db=db,  # 부른 쪽 세션에 담는다. 새 세션을 열면 주문이 세션에서 떨어진다.
    )


def add_file_log(order: Order, user_id: int | None, filename: str, key: str) -> None:
    """수정 요청에 붙일 파일을 올렸다는 감사 기록을 남기고 바로 저장한다. 파일만 올리는 길이라 함께 저장할 것이 없다."""
    context = order_audit_context(order)
    log_access(
        describe_order_action(
            order_id=order.id, action="DRAWING_GATEWAY_FILE_UPLOADED", note=filename, **context),
        user_id,
        action="DRAWING_GATEWAY_FILE_UPLOADED", target_type="order", target_id=int(order.id),
        detail={"filename": filename, "storage_key": key, **context},
    )
