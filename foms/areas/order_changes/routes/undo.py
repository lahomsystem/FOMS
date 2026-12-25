"""바꾼 것을 되돌리는 주소."""

import copy
import hashlib
import json
import uuid
from typing import Any, Dict, List

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_changes.service.field_restore import RestoreRejected, apply_restore, plan_restore
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order, OrderEvent, OrderFieldChange, SecurityLog, User


class CompensationRejected(Exception):
    """typed compensation 을 안전하게 적용할 수 없음(예: 후속 변경으로 현재 값 불일치).

    Attributes:
        message: 사용자 표시 메시지.
        status_code: HTTP 상태(기본 409 conflict).
    """

    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _split_names(value: object) -> "list[str]":
    """쉼표 구분 이름 문자열을 정규화된 이름 리스트로(‘None’·공백 제거)."""
    if not isinstance(value, str):
        return []
    return [x.strip() for x in value.split(',') if x.strip() and x.strip().lower() != 'none']


def _current_drawing_ids(sd: dict) -> "list[int]":
    """structured_data 의 현재 도면 담당자 user id 리스트(정수만)."""
    assignments = sd.get('assignments') if isinstance(sd.get('assignments'), dict) else {}
    ids = assignments.get('drawing_assignee_user_ids')
    return [int(x) for x in ids if str(x).isdigit()] if isinstance(ids, list) else []


def _compensate_drawing_assignee(db, sd: dict, payload: dict) -> dict:
    """DRAWING_ASSIGNEE_SET 을 되돌린다 — 고정 target 만 쓰는 typed compensation.

    ``assignments.drawing_assignee_user_ids`` 를 event 의 before 상태로 복원하고 파생
    projection(``drawing_assignees``, ``shipment.drawing_managers``) 을 재동기화한다.
    이 handler 가 만지는 key 는 코드로 고정 — 임의 JSON-path 는 없다.

    Args:
        db: 요청 DB 세션.
        sd: 수정할 structured_data(deepcopy, 호출자가 flag_modified/commit).
        payload: 되돌릴 event 의 payload(before_ids/after_ids/before/after).

    Returns:
        보상 event 기록용 dict(target, reverted_value, event_before, event_after).

    Raises:
        CompensationRejected: 현재 값이 event 의 after 예상과 달라 되돌릴 수 없음(409).
    """
    target = 'assignments.drawing_assignee_user_ids'
    after_value = payload.get('after')
    before_value = payload.get('before')
    current_ids = sorted(_current_drawing_ids(sd))

    # after(예상) 상태 확인 — 후속 변경이 있으면 되돌리지 않는다(compensation 불변).
    after_ids = payload.get('after_ids') if isinstance(payload.get('after_ids'), list) else None
    if after_ids is not None:
        expected = sorted(int(x) for x in after_ids if str(x).isdigit())
        if current_ids != expected:
            raise CompensationRejected(
                f'현재 값({current_ids})이 예상 값({expected})과 다릅니다. '
                '이미 다른 변경이 발생했을 수 있습니다.'
            )
    else:
        # 구(舊) event: 이름 기반 비교로 폴백.
        expected_names = _split_names(after_value)
        if expected_names:
            users_now = db.query(User).filter(User.id.in_(current_ids)).all() if current_ids else []  # perf-ok: revert display id batch
            current_names = sorted(u.name for u in users_now if u.name)
            if current_names != sorted(expected_names):
                raise CompensationRejected(
                    f'현재 값({current_names})이 예상 값({sorted(expected_names)})과 다릅니다. '
                    '이미 다른 변경이 발생했을 수 있습니다.'
                )

    # before(되돌릴) id 해석 — id 우선, 구 event 는 이름 폴백.
    before_ids = payload.get('before_ids') if isinstance(payload.get('before_ids'), list) else None
    if before_ids is None:
        names = _split_names(before_value)
        if names:
            users_prev = db.query(User).filter(User.name.in_(names), User.is_active == True).all()  # perf-ok: revert name batch
            before_ids = [u.id for u in users_prev]
        else:
            before_ids = []
    before_ids = [int(x) for x in before_ids if str(x).isdigit()]

    # 고정 target + 파생 projection 만 기록(임의 key write 없음).
    assignments = sd.get('assignments') if isinstance(sd.get('assignments'), dict) else {}
    assignments['drawing_assignee_user_ids'] = before_ids
    sd['assignments'] = assignments

    restored = db.query(User).filter(User.id.in_(before_ids), User.is_active == True).all() if before_ids else []  # perf-ok: revert id batch
    sd['drawing_assignees'] = [{'id': u.id, 'name': u.name, 'team': u.team} for u in restored]
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    shipment['drawing_managers'] = [u.name for u in restored if u.name]
    sd['shipment'] = shipment

    return {
        'target': target,
        'reverted_value': before_ids,
        'event_before': after_value,
        'event_after': before_value,
    }


# event_type → typed compensation handler. 여기 없는 event_type 은 되돌릴 수 없다(400).
_COMPENSATION_REGISTRY = {
    'DRAWING_ASSIGNEE_SET': _compensate_drawing_assignee,
}


@login_required
def api_compensate_change_event(order_id, event_id):
    """등록된 typed compensation 으로만 변경을 되돌린다(generic JSON-path revert 대체).

    ``_COMPENSATION_REGISTRY`` 에 event_type 이 등록된 변경만 되돌리고, 각 compensation 은
    만지는 key·효과가 코드로 고정된다(요청이 임의 target/JSON-path 를 지정할 수 없다).
    미등록 event_type 은 400.

    Args:
        order_id: 대상 주문 ID.
        event_id: 되돌릴 OrderEvent ID.

    Returns:
        JSON ``{success, message, reverted_target, new_value}`` / 실패 시 4xx·5xx.
    """
    try:
        data = request.get_json() or {}
        reason = data.get('reason', '').strip()
        if not reason:
            return jsonify({'success': False, 'message': '되돌리기 사유를 입력해주세요.'}), 400

        db = get_db()
        user_id = session.get('user_id')
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        event = db.query(OrderEvent).filter(
            OrderEvent.id == event_id,
            OrderEvent.order_id == order_id
        ).first()
        if not event:
            return jsonify({'success': False, 'message': '이벤트를 찾을 수 없습니다.'}), 404

        # 권한 고정: ADMIN 또는 이벤트 생성자 본인(typed compensation 내부 고정).
        if user.role != 'ADMIN' and event.created_by_user_id != user_id:
            return jsonify({'success': False, 'message': '본인이 생성한 이벤트만 되돌릴 수 있습니다.'}), 403

        handler = _COMPENSATION_REGISTRY.get(event.event_type)
        if handler is None:
            return jsonify({'success': False, 'message': '이 변경 유형은 되돌릴 수 없습니다.'}), 400

        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = event.payload or {}
        sd = copy.deepcopy(order.structured_data or {})

        try:
            result = handler(db, sd, payload)
        except CompensationRejected as rej:
            return jsonify({'success': False, 'message': rej.message}), rej.status_code

        order.structured_data = sd
        flag_modified(order, "structured_data")

        revert_payload = {
            'domain': payload.get('domain', 'UNKNOWN'),
            'action': 'REVERTED',
            'target': result['target'],
            'before': result['event_before'],
            'after': result['event_after'],
            'reverted_value': result['reverted_value'],
            'change_method': 'API_COMPENSATE',
            'source_screen': 'change_log_viewer',
            'reason': reason,
            'reverted_event_id': event_id,
            'original_event_type': event.event_type,
        }
        db.add(OrderEvent(
            order_id=order_id,
            event_type='CHANGE_REVERTED',
            payload=revert_payload,
            created_by_user_id=user_id
        ))
        db.add(SecurityLog(
            user_id=user_id,
            message=f"주문 #{order_id} 변경 되돌리기(typed): {result['target']}"
        ))
        db.commit()

        return jsonify({
            'success': True,
            'message': '변경이 성공적으로 되돌려졌습니다.',
            'reverted_target': result['target'],
            'new_value': result['reverted_value']
        })

    except Exception as e:
        db = get_db()
        db.rollback()
        log_handled_exception()
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
def api_restore_field_change(order_id: int, change_id: int):
    """변경 원장 행 하나를 근거로 그 필드를 이전 값으로 되돌린다 (RESTORE-GUI-01 T1).

    요청은 **원장 행 id 하나**만 받는다 — 경로도 값도 서버가 기록에서 읽으므로 임의
    ``structured_data`` 경로 쓰기가 성립하지 않는다(제거된 generic revert 라우트를 위험 없이
    대체하는 지점이다). 판정·거부 규칙은 :mod:`foms.services.orders.field_restore` 가 소유한다.

    쓰기는 :func:`~foms.services.orders.revision.execute_order_mutation` 으로 감싸 row lock·
    version bump·idempotency receipt 를 얻는다(직접 ``flag_modified`` 금지 — mutation writer
    인벤토리에서 EXTERNAL 로 새지 않게).

    Args:
        order_id: 대상 주문 ID.
        change_id: 되돌릴 ``order_field_changes`` 행 ID.

    Returns:
        JSON ``{'success', 'data': {'path', 'restored_to'}}`` / 실패 시 4xx·5xx.
    """
    db = get_db()
    try:
        data = request.get_json(silent=True) or {}
        reason = str(data.get('reason') or '').strip()
        if not reason:
            return jsonify({'success': False, 'error': '되돌리기 사유를 입력해주세요.'}), 400

        user_id = session.get('user_id')
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'error': '사용자를 찾을 수 없습니다.'}), 401

        row = db.query(OrderFieldChange).filter(
            OrderFieldChange.id == change_id,
            OrderFieldChange.order_id == order_id,
        ).first()
        if row is None:
            return jsonify({'success': False, 'error': '변경 기록을 찾을 수 없습니다.'}), 404

        # 권한: ADMIN 또는 그 변경을 만든 본인(기존 typed compensation 과 같은 규칙).
        if user.role != 'ADMIN' and row.actor_user_id != user_id:
            return jsonify({'success': False, 'error': '본인이 만든 변경만 되돌릴 수 있습니다.'}), 403

        order = db.query(Order).filter(Order.id == order_id).first()
        if order is None:
            return jsonify({'success': False, 'error': '주문을 찾을 수 없습니다.'}), 404

        current_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        try:
            plan_restore(row, current_sd)
        except RestoreRejected as rejected:
            return jsonify({'success': False, 'error': rejected.message}), rejected.status_code

        change_set_id = str(uuid.uuid4())
        body = {'change_id': change_id, 'reason': reason, 'change_set': change_set_id}
        applied: Dict[str, Any] = {}

        def _mutate(sess, orders: List[Order]) -> Dict[int, List[str]]:
            """잠긴 row 아래에서 복원을 적용한다(쓰기 본체는 정본 mutator 소유)."""
            locked = orders[0]
            applied.update(apply_restore(
                sess, locked, row,
                actor_user_id=user_id,
                change_set_id=change_set_id,
            ))
            return {locked.id: [f'ORDER_DETAIL:{locked.id}', 'ORDERS_INDEX']}

        try:
            execute_order_mutation(
                db,
                actor_user_id=user_id,
                policy_id='ORDER_FIELD_RESTORE',
                order_ids=[order_id],
                scope_hash=hashlib.sha256(
                    f'ORDER_FIELD_RESTORE:{order_id}:{change_id}'.encode('utf-8')
                ).hexdigest(),
                request_hash=hashlib.sha256(
                    json.dumps(body, sort_keys=True, ensure_ascii=False).encode('utf-8')
                ).hexdigest(),
                mutation=_mutate,
                idempotency_key=(request.headers.get('Idempotency-Key') or '')[:64] or None,
            )
        except RestoreRejected as rejected:
            db.rollback()
            return jsonify({'success': False, 'error': rejected.message}), rejected.status_code
        except RevisionError as conflict:
            db.rollback()
            return jsonify({'success': False, 'error': f'동시 수정이 감지됐습니다: {conflict}'}), 409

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
        db.commit()

        return jsonify({'success': True, 'data': {
            'path': applied['path'],
            'restored_to': applied['before'],
        }})

    except Exception:
        db.rollback()
        log_handled_exception()
        return jsonify({'success': False, 'error': '되돌리기 처리 중 오류가 발생했습니다.'}), 500
