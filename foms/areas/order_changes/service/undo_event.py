"""주문에 있었던 일 하나를 되돌리고 기록을 남긴다."""

from __future__ import annotations

import copy
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_changes.queries.history import find_user
from foms.areas.order_changes.queries.undo import find_event
from foms.areas.order_changes.service.field_history import Answer
from foms.areas.order_changes.service.undo_drawing import CompensationRejected, compensate_drawing_assignee
from foms.core.order_doc import lock_order_row
from models import OrderEvent, SecurityLog

# 일의 종류마다 되돌리는 함수. 여기 없는 종류는 되돌릴 수 없다.
_COMPENSATION_REGISTRY = {
    'DRAWING_ASSIGNEE_SET': compensate_drawing_assignee,
}


def undo_event(db: Any, order_id: int, event_id: int, user_id: Optional[int], reason: str) -> Answer:
    """되돌릴 수 있는 일이면 되돌리고 저장한다."""
    event, refusal = _find_undoable_event(db, order_id, event_id, user_id)
    if refusal:
        return refusal
    order = lock_order_row(db, order_id)
    if not order:
        return _refuse('주문을 찾을 수 없습니다.', 404)

    payload = event.payload or {}
    sd = copy.deepcopy(order.structured_data or {})
    try:
        result = _COMPENSATION_REGISTRY[event.event_type](db, sd, payload)
    except CompensationRejected as rejected:
        return _refuse(rejected.message, rejected.status_code)

    order.structured_data = sd
    flag_modified(order, "structured_data")
    _record_undo(db, event, result, user_id, reason)
    db.commit()
    return {
        'success': True,
        'message': '변경이 성공적으로 되돌려졌습니다.',
        'reverted_target': result['target'],
        'new_value': result['reverted_value']
    }, 200


def _find_undoable_event(
    db: Any, order_id: int, event_id: int, user_id: Optional[int],
) -> tuple[Optional[OrderEvent], Optional[Answer]]:
    """되돌릴 일을 찾는다. 관리자가 아니면 자기가 한 일만 되돌릴 수 있다. 안 되면 거절하는 답을 준다."""
    user = find_user(db, user_id)
    if not user:
        return None, _refuse('사용자를 찾을 수 없습니다.', 401)
    event = find_event(db, order_id, event_id)
    if not event:
        return None, _refuse('이벤트를 찾을 수 없습니다.', 404)
    if user.role != 'ADMIN' and event.created_by_user_id != user_id:
        return None, _refuse('본인이 생성한 이벤트만 되돌릴 수 있습니다.', 403)
    if event.event_type not in _COMPENSATION_REGISTRY:
        return None, _refuse('이 변경 유형은 되돌릴 수 없습니다.', 400)
    return event, None


def _refuse(message: str, status: int) -> Answer:
    """까닭을 적어 거절하는 답."""
    return {'success': False, 'message': message}, status


def _record_undo(
    db: Any, event: OrderEvent, result: dict[str, Any], user_id: Optional[int], reason: str,
) -> None:
    """되돌린 일을 주문 기록과 활동 기록에 남긴다. 저장은 부른 쪽이 한다."""
    order_id = event.order_id
    db.add(OrderEvent(
        order_id=order_id,
        event_type='CHANGE_REVERTED',
        payload={
            'domain': (event.payload or {}).get('domain', 'UNKNOWN'),
            'action': 'REVERTED',
            'target': result['target'],
            'before': result['event_before'],
            'after': result['event_after'],
            'reverted_value': result['reverted_value'],
            'change_method': 'API_COMPENSATE',
            'source_screen': 'change_log_viewer',
            'reason': reason,
            'reverted_event_id': event.id,
            'original_event_type': event.event_type,
        },
        created_by_user_id=user_id
    ))
    db.add(SecurityLog(
        user_id=user_id,
        message=f"주문 #{order_id} 변경 되돌리기(typed): {result['target']}"
    ))
