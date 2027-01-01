"""한 주문의 바뀜과 내가 한 바뀜을 차례로 보여 주는 주소."""

from flask import jsonify, request, session

from foms.areas.order_changes.service.change_events import list_my_changes, list_order_changes
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


@login_required
def api_order_change_events(order_id):
    """한 주문의 바뀜을 최근 것부터 돌려준다. 관리자가 아니면 자기가 한 것만 나온다."""
    try:
        answer, status = list_order_changes(
            get_db(), order_id, session.get('user_id'), lambda: request.args.get('limit', 100))
        return jsonify(answer), status
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 화면이 읽을 수 있는 답을 준다
        log_handled_exception()
        return jsonify({'success': False, 'message': '변경 이력을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
def api_my_change_events():
    """내가 여러 주문에서 한 바뀜을 최근 것부터 돌려준다."""
    try:
        answer, status = list_my_changes(
            get_db(), session.get('user_id'), lambda: request.args.get('limit', 200))
        return jsonify(answer), status
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 화면이 읽을 수 있는 답을 준다
        log_handled_exception()
        return jsonify({'success': False, 'message': '서버에서 문제가 생겼습니다. 잠시 뒤 다시 해 주세요.'}), 500
