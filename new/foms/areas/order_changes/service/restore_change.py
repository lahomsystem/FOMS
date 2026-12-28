"""바뀐 칸 하나를 앞의 값으로 되돌려 저장하고 기록을 남긴다."""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any, Callable, Optional

from foms.areas.order_changes.queries.history import find_order, find_user
from foms.areas.order_changes.queries.undo import find_field_change
from foms.areas.order_changes.service.field_history import Answer
from foms.areas.order_changes.service.field_restore import (
    RestoreRejected,
    apply_restore,
    plan_restore,
)
from foms.areas.order_rules.service.mutation import RevisionError, execute_order_mutation
from models import Order, OrderEvent, OrderFieldChange, SecurityLog


def restore_change(
    db: Any, order_id: int, change_id: int, user_id: Optional[int], reason: str,
    read_key: Callable[[], Optional[str]],
) -> Answer:
    """되돌릴 수 있는 칸이면 되돌리고 저장한다.

    ``read_key`` 는 같은 요청이 두 번 왔는지 가리는 번호를 읽는다. 쓰기 바로 앞에서 부른다.
    """
    row, refusal = _find_own_change(db, order_id, change_id, user_id)
    if refusal:
        return refusal
    order = find_order(db, order_id)
    if order is None:
        return _refuse('주문을 찾을 수 없습니다.', 404)
    current_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    try:
        plan_restore(row, current_sd)
    except RestoreRejected as rejected:
        return _refuse(rejected.message, rejected.status_code)

    try:
        applied = _write_restore(db, order_id, row, user_id, reason, read_key)
    except RestoreRejected as rejected:
        db.rollback()
        return _refuse(rejected.message, rejected.status_code)
    except RevisionError as conflict:
        db.rollback()
        return _refuse(f'동시 수정이 감지됐습니다: {conflict}', 409)

    _record_restore(db, order_id, change_id, applied, user_id, reason)
    db.commit()
    return {'success': True, 'data': {
        'path': applied['path'],
        'restored_to': applied['before'],
    }}, 200


def _find_own_change(
    db: Any, order_id: int, change_id: int, user_id: Optional[int],
) -> tuple[Optional[OrderFieldChange], Optional[Answer]]:
    """되돌릴 칸을 찾는다. 관리자가 아니면 자기가 바꾼 칸만 되돌릴 수 있다. 안 되면 거절하는 답을 준다."""
    user = find_user(db, user_id)
    if not user:
        return None, _refuse('사용자를 찾을 수 없습니다.', 401)
    row = find_field_change(db, order_id, change_id)
    if row is None:
        return None, _refuse('변경 기록을 찾을 수 없습니다.', 404)
    if user.role != 'ADMIN' and row.actor_user_id != user_id:
        return None, _refuse('본인이 만든 변경만 되돌릴 수 있습니다.', 403)
    return row, None


def _refuse(message: str, status: int) -> Answer:
    """까닭을 적어 거절하는 답."""
    return {'success': False, 'error': message}, status


def _write_restore(
    db: Any, order_id: int, row: OrderFieldChange, user_id: Optional[int], reason: str,
    read_key: Callable[[], Optional[str]],
) -> dict[str, Any]:
    """주문을 잠그고 되돌린 값을 적는다. 잠근 뒤에 되돌려도 되는지 한 번 더 본다."""
    change_id = row.id
    change_set_id = str(uuid.uuid4())
    body = {'change_id': change_id, 'reason': reason, 'change_set': change_set_id}
    applied: dict[str, Any] = {}

    def mutate(session: Any, orders: list[Order]) -> dict[int, list[str]]:
        """잠근 주문에 적고, 비워야 할 화면 저장분의 이름을 알려 준다."""
        locked = orders[0]
        applied.update(apply_restore(
            session, locked, row,
            actor_user_id=user_id,
            change_set_id=change_set_id,
        ))
        return {locked.id: [f'ORDER_DETAIL:{locked.id}', 'ORDERS_INDEX']}

    execute_order_mutation(
        db,
        actor_user_id=user_id,
        policy_id='ORDER_FIELD_RESTORE',
        order_ids=[order_id],
        scope_hash=_sha256(f'ORDER_FIELD_RESTORE:{order_id}:{change_id}'),
        request_hash=_sha256(json.dumps(body, sort_keys=True, ensure_ascii=False)),
        mutation=mutate,
        idempotency_key=(read_key() or '')[:64] or None,
    )
    return applied


def _sha256(text: str) -> str:
    """글을 짧은 지문으로 바꾼다."""
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _record_restore(
    db: Any, order_id: int, change_id: int, applied: dict[str, Any], user_id: Optional[int], reason: str,
) -> None:
    """되돌린 일을 주문 기록과 활동 기록에 남긴다. 저장은 부른 쪽이 한다."""
    db.add(OrderEvent(
        order_id=order_id,
        event_type='CHANGE_REVERTED',
        payload={
            'domain': 'ORDER_FIELD',
            'action': 'RESTORED',
            'target': applied['path'],
            'before': applied['after'],
            'after': applied['before'],
            'reason': reason,
            'restored_change_id': change_id,
            'change_method': 'API_FIELD_RESTORE',
            'source_screen': 'order_change_history',
        },
        created_by_user_id=user_id,
    ))
    db.add(SecurityLog(
        user_id=user_id,
        action='ORDER_FIELD_RESTORED',
        target_type='ORDER',
        target_id=order_id,
        message=f"주문 #{order_id} 필드 되돌리기: {applied['path']}",
    ))
