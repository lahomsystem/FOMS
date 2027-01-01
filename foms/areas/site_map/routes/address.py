"""지도에서 주문 주소를 고치는 주소."""

import hashlib
import json

from flask import current_app, g, jsonify, request
from sqlalchemy.orm import Session

from foms.core.auth import log_access, login_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.erp_permissions import erp_edit_required
from foms.services.order_geocode import reset_order_geocode_on_address_change
from foms.services.order_geocode_outbox import enqueue_order_address_geocode
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order

#: 같은 주소 수정이 두 번 처리되지 않게 가려내는 이름. 고칠 권한은 erp_edit_required 가 확인한다.
UPDATE_ADDRESS_POLICY_ID = 'ERP_EDIT'


class _Rejected(Exception):
    """받은 값으로는 저장할 수 없다. 까닭 글과 답 번호를 싣는다."""

    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


def _read_new_address():
    """새 주소. 비었으면 받지 않는다."""
    address = ((request.get_json() or {}).get('address') or '').strip()
    if not address:
        raise _Rejected('주소를 입력해주세요.', 400)
    return address


def _read_seen_version(order_id):
    """화면이 보던 주문 버전(If-Match). 안 보냈으면 None 이고 버전을 견주지 않는다."""
    raw = (request.headers.get('If-Match') or '').strip().strip('"')
    if not raw:
        return None
    try:
        return {order_id: int(raw)}
    except ValueError:
        raise _Rejected('If-Match 형식이 올바르지 않습니다.', 400) from None


def _sha256(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _save_address(db, order_id, new_address, *, expected_versions, user_id):
    """주소를 바꾸고 옛 좌표를 지운 뒤, 새 좌표 찾기를 같은 저장 묶음에 예약한다."""

    def _mutate(sess: Session, orders):
        o = orders[0]
        reset_order_geocode_on_address_change(o, new_address)
        enqueue_order_address_geocode(sess, o, address=new_address, actor_user_id=user_id)
        return {o.id: [f'ORDER_DETAIL:{o.id}', 'ORDERS_INDEX', 'MEASUREMENT']}

    return execute_order_mutation(
        db,
        actor_user_id=user_id,
        policy_id=UPDATE_ADDRESS_POLICY_ID,
        order_ids=[order_id],
        expected_versions=expected_versions,
        idempotency_key=(request.headers.get('Idempotency-Key') or '').strip() or None,
        scope_hash=_sha256(f'{UPDATE_ADDRESS_POLICY_ID}:{order_id}'),
        request_hash=_sha256(json.dumps({'address': new_address}, sort_keys=True, ensure_ascii=False)),
        mutation=_mutate,
    )


def _log_address_change(order, order_id, user_id):
    """주소를 고쳤다는 사실만 남긴다. 주소 값은 개인정보라 적지 않는다."""
    address_context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order_id, action="ORDER_ADDRESS_UPDATED", **address_context),
        user_id,
        auto_commit=False,
        action="ORDER_ADDRESS_UPDATED", target_type="order", target_id=int(order_id),
        detail=address_context,
    )


def _saved_reply(new_address, outcome):
    """저장했다는 답. 좌표는 뒤에서 찾으므로 늘 '찾는 중'이다."""
    resp = jsonify({
        'success': True,
        'address': new_address,
        'conversion_status': 'pending',
        'latitude': None,
        'longitude': None,
        'geocode_queued': True,
        'mutation_receipt': outcome.read_receipt_id,
    })
    for header, hvalue in outcome.headers.items():
        resp.headers[header] = hvalue
    return resp


@login_required
@erp_edit_required
def api_update_order_address(order_id):
    """주문 주소를 고친다. 저장과 좌표 찾기 예약과 기록은 한 번에 끝나거나 모두 되돌린다."""
    db: Session = get_db()
    try:
        new_address = _read_new_address()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise _Rejected('주문을 찾을 수 없습니다.', 404)
        expected_versions = _read_seen_version(order_id)
        user_id = getattr(getattr(g, 'current_user', None), 'id', None)
        outcome = _save_address(db, order_id, new_address, expected_versions=expected_versions, user_id=user_id)
        _log_address_change(order, order_id, user_id)
        db.commit()
        return _saved_reply(new_address, outcome)
    except _Rejected as rejected:
        return jsonify({'success': False, 'message': str(rejected)}), rejected.status
    except RevisionError as rev:
        db.rollback()
        return jsonify({'success': False, 'message': str(rev), 'code': rev.error_code}), rev.status_code
    except Exception as e:  # noqa: BLE001 — 무엇이 틀려도 되돌리고, 화면이 읽는 모양으로 답한다
        db.rollback()
        current_app.logger.error(
            "update_address error for order_id=%s: %s",
            order_id,
            e,
            exc_info=True,
        )
        return jsonify({'success': False, 'message': '주소를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


#: 옛 주소 이름마다 대신 답할 함수.
NEW_VIEWS = {"erp_map.api_update_order_address": api_update_order_address}
