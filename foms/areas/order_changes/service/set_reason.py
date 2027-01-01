"""저장 한 번에 바꾼 까닭을 붙이고 기록을 남긴다."""

from __future__ import annotations

from typing import Any, Callable, Optional

from foms.areas.order_changes.service.field_history import Answer, find_order_and_user
from foms.areas.order_changes.service.reasons import ReasonAttachError, attach_reason, reason_label
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.error_logging import words_for_screen
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderChangeReason


def set_change_reason(
    db: Any, order_id: int, user_id: Optional[int], read_payload: Callable[[], Any],
) -> Answer:
    """까닭을 붙이고 저장한다. 본문은 주문과 직원을 찾은 뒤에 읽는다."""
    order, user, refusal = find_order_and_user(db, order_id, user_id)
    if refusal:
        return refusal

    payload = read_payload()
    try:
        reason = attach_reason(
            db,
            order_id=order_id,
            change_set_id=str(payload.get('change_set') or ''),
            code=payload.get('code'),
            note=payload.get('note'),
            actor_user_id=user.id,
            is_admin=(user.role == 'ADMIN'),
        )
    except ValueError as invalid:
        words = words_for_screen(invalid, '사유를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.', 'change-reason')
        return {'success': False, 'error': words}, 400
    except ReasonAttachError as refused:
        return {'success': False, 'error': str(refused)}, refused.status

    _log_reason(order, reason, user.id)
    db.commit()
    return {'success': True, 'data': {'reason': {
        'code': reason.reason_code,
        'label': reason_label(reason.reason_code),
        'note': reason.reason_note,
    }}}, 200


def _log_reason(order: Order, reason: OrderChangeReason, user_id: int) -> None:
    """누가 어떤 까닭을 붙였는지 활동 기록에 남긴다. 저장은 부른 쪽이 한다."""
    log_access(
        describe_order_action(
            order_id=order.id,
            action='ORDER_CHANGE_REASON_SET',
            note=reason_label(reason.reason_code),
            **order_audit_context(order),
        ),
        user_id,
        auto_commit=False,
        action='ORDER_CHANGE_REASON_SET', target_type='order', target_id=int(order.id),
        detail={
            'change_set': reason.change_set_id,
            'reason_code': reason.reason_code,
            'reason_note': reason.reason_note,
        },
    )
