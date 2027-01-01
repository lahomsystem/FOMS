"""도면 마법사의 도면을 읽고 저장하는 주소."""

import hashlib
import json
import logging
from typing import Any, Callable, Optional

from flask import Response, jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.factory import factory_by_sheet
from foms.areas.drawing_wizard.queries.common import load_order
from foms.areas.drawing_wizard.queries.state import build_measure_photos
from foms.areas.drawing_wizard.routes.common import audit_auto_assign, audit_wizard
from foms.areas.drawing_wizard.service.common import (
    can_save_wizard,
    invalidate_after_auto_assign,
    load_structured_data,
)
from foms.areas.drawing_wizard.service.defaults import build_wizard_defaults, resolve_assignee_drew_en
from foms.areas.drawing_wizard.service.pending_versions import pending_list
from foms.areas.drawing_wizard.service.state import (
    WizardStaleError,
    build_products,
    count_objects,
    parse_item_index,
    save_locked_state,
)
from foms.areas.drawing_wizard.service.validate import validate_wizard_state
from foms.services.install_checklist.notice import tell_crew
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.orders.revision import MutationResult, RevisionError, execute_order_mutation
from foms.services.shipment.orderer_logos import load_entries as load_logo_entries
from foms.services.shipment.orderer_logos import logo_options
from models import Order, User

logger = logging.getLogger(__name__)

MSG_NOT_FOUND = '주문을 찾을 수 없습니다.'
MSG_FORBIDDEN = '도면 담당자·도면팀 또는 관리자만 저장할 수 있습니다.'

#: 화면이 고치던 도면이 서버에서 사라졌을 때 보이는 글(``conflict_reason='vanished'``).
_MSG_STATE_VANISHED = '서버에 저장된 도면 상태를 찾을 수 없습니다. 새로고침해 다시 확인해 주세요.'

#: 처리 기록에 어느 저장인지 적는 이름. 누가 저장할 수 있는지를 정하는 정책 이름과는 다르다.
DRAWING_WIZARD_PUT_POLICY_ID = 'DRAWING_WIZARD_PUT'


@login_required
def api_get_drawing_wizard(order_id):
    """저장된 도면과 자동으로 채울 값, 저장할 수 있는지를 준다."""
    db = get_db()
    order = load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': MSG_NOT_FOUND}), 404

    sd = load_structured_data(order)
    current_user = get_user_by_id(session.get('user_id'))
    customer_name = (((sd.get('parties') or {}).get('customer') or {}).get('name')) or '-'
    item_index = parse_item_index(request.args.get('item'))

    return jsonify({
        'success': True,
        'data': {
            'order_id': order_id,
            'customer_name': customer_name,
            'state': sd.get('drawing_wizard') or None,
            'defaults': build_wizard_defaults(order, sd, current_user, item_index=item_index),
            'products': build_products(db, order),
            'measure_photos': build_measure_photos(db, order),
            'drew_assignee_en': resolve_assignee_drew_en(sd),
            'can_save': can_save_wizard(current_user, order),
            'drew_default': current_user.name if current_user else '',
            'pending_count': len(pending_list(sd)),
            # 시트마다의 공장. 도면 저장 값에는 넣지 않는다. 2공장 시트만 적고, 없으면 1공장이다.
            'factory_by_sheet': factory_by_sheet(sd),
            # 로고 팝업 버튼 — 출고 설정 '발주사 로고' 에 등록한 발주사들(자체 상표 둘은 팝업에 늘 있다).
            'logo_options': logo_options(load_logo_entries(db)),
        },
    })


def _run_wizard_mutation(
    db: Session, order_id: int, current_user: User, data: dict, mutation: Callable
) -> MutationResult:
    """주문을 잠그고 ``mutation`` 으로 고친 뒤 주문 버전을 올리고 처리 기록을 남긴다. 커밋은 부르는 쪽이 한다.

    화면이 ``If-Match`` 로 주문 버전을 보내면 그 버전일 때만 저장한다. 도면 저장은 같은 요청을 다시 보내도
    새로 저장하는 일이라 요청 번호는 쓰지 않는다.

    :param current_user: 저장하는 사람. 처리 기록에 남는다.
    :param data: 화면이 보낸 값. 어떤 요청이었는지 처리 기록에 남긴다.
    :param mutation: 주문을 잠근 채로 부를 함수.
    """
    if_match_raw = (request.headers.get('If-Match') or '').strip().strip('"')
    expected_versions = {order_id: int(if_match_raw)} if if_match_raw.isdigit() else None
    scope_hash = hashlib.sha256(f'{DRAWING_WIZARD_PUT_POLICY_ID}:{order_id}'.encode()).hexdigest()
    request_hash = hashlib.sha256(
        json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()
    return execute_order_mutation(
        db,
        actor_user_id=current_user.id,
        policy_id=DRAWING_WIZARD_PUT_POLICY_ID,
        order_ids=[order_id],
        expected_versions=expected_versions,
        scope_hash=scope_hash,
        request_hash=request_hash,
        mutation=mutation,
    )


def _order_to_save(db: Session, order_id: int) -> tuple[Optional[Order], Optional[User], Any]:
    """저장할 주문과 저장하는 사람을 찾는다. 셋째 값은 거절하는 답이고, 저장해도 되면 ``None`` 이다."""
    order = load_order(db, order_id)
    if not order:
        return None, None, (jsonify({'success': False, 'message': MSG_NOT_FOUND}), 404)
    current_user = get_user_by_id(session.get('user_id'))
    if not can_save_wizard(current_user, order):
        return None, None, (jsonify({'success': False, 'message': MSG_FORBIDDEN}), 403)
    return order, current_user, None


def _audit_saved(order: Order, data: dict, captured: dict) -> None:
    """도면 저장을 감사 기록으로 남긴다. 한 줄만 봐도 몇 장 몇 개가 몇 장 몇 개로 바뀌었는지 알 수 있게 적는다."""
    sheets = data['state'].get('sheets') or []
    audit_wizard(order, "DRAWING_WIZARD_SAVED", extra={
        # 자동 저장인지 사람이 눌렀는지는 화면이 보낸 이 값으로만 알 수 있다.
        "auto": bool(data.get('auto')),
        "sheets_before": captured['sheets_before'],
        "objects_before": captured['objects_before'],
        "sheets": len(sheets),
        "objects": count_objects(sheets),
    })
    audit_auto_assign(order, captured['auto_assigned'])


def _stale_answer(stale: WizardStaleError) -> tuple[Response, int]:
    """도면이 그사이 바뀌었거나 사라져 저장하지 않았다는 답."""
    return jsonify({
        'success': False,
        'error': 'conflict',
        'message': (_MSG_STATE_VANISHED if stale.reason == 'vanished'
                    else '다른 사용자가 먼저 저장했습니다.'),
        'server_updated_at': stale.server_updated_at,
        'server_updated_by_name': stale.server_updated_by_name,
        'conflict_reason': stale.reason,
    }), 409


def _saved_answer(outcome: MutationResult, captured: dict) -> Response:
    """저장했다는 답. 화면이 다음에 저장할 때 되보낼 때와 주문 버전을 함께 준다."""
    resources = outcome.body.get('resources') or [{}]
    resp = jsonify({
        'success': True,
        'data': {'updated_at': captured['updated_at'],
                 'auto_assigned': captured['auto_assigned'],
                 'sheet_lock': captured['sheet_lock']},
        'mutation_receipt': outcome.read_receipt_id,
        'mutation_version': resources[0].get('resulting_version'),
    })
    for header, value in outcome.headers.items():
        resp.headers[header] = value
    return resp


def _save_and_answer(db: Session, order: Order, current_user: User, data: dict) -> Any:
    """검사를 통과한 도면을 저장하고 커밋한 뒤 답을 만든다. 그사이 도면이 바뀌었으면 되돌리고 409 를 준다."""
    captured: dict = {}

    def _mutate(sess: Session, orders: list) -> dict:
        """잠근 주문에 저장하고, 다시 읽어야 할 화면의 이름을 준다."""
        locked = orders[0]
        captured.update(save_locked_state(sess, locked, data, current_user))
        detail = f'ORDER_DETAIL:{locked.id}'
        return {locked.id: ['ORDERS_INDEX', detail] if captured['auto_assigned'] else [detail]}

    try:
        outcome = _run_wizard_mutation(db, order.id, current_user, data, _mutate)
        _audit_saved(order, data, captured)
        db.commit()
    except WizardStaleError as stale:
        db.rollback()
        return _stale_answer(stale)
    except RevisionError as rev:
        db.rollback()
        return jsonify({'success': False, 'error': rev.error_code, 'message': str(rev)}), rev.status_code
    invalidate_after_auto_assign(captured['auto_assigned'])
    tell_crew(db, order, captured['checklist_news'], current_user.id)
    return _saved_answer(outcome, captured)


@login_required
def api_put_drawing_wizard(order_id):
    """마법사의 도면을 저장한다.

    주문을 잠근 채로 최신 도면을 다시 읽어, 화면이 불러온 뒤로 다른 사람이 저장했으면 409 로 알린다.
    저장 · 주문 버전 · 처리 기록 · 감사 기록은 한 번에 커밋한다.
    """
    db = None
    try:
        db = get_db()
        order, current_user, refused = _order_to_save(db, order_id)
        if refused:
            return refused
        data = request.get_json(silent=True) or {}
        error = validate_wizard_state(data.get('state'), order_id)
        if error:
            return jsonify({'success': False, 'message': error}), 400
        return _save_and_answer(db, order, current_user, data)
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("drawing-wizard PUT rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard PUT failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': '도면을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
