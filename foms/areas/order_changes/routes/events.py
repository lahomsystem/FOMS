"""주문에 있었던 일과 바뀐 칸을 보여 주는 주소."""

from flask import jsonify, request, session

from foms.areas.order_changes.service.field_history import list_order_events, read_field_changes
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


@login_required
def api_order_events(order_id):
    """주문에 있었던 일을 최근 것부터 돌려준다.

    주소에 ``event_type`` 을 쉼표로 이어 적으면 그 종류만, ``limit`` 을 적으면 그만큼만(1~200개) 준다.
    """
    try:
        db = get_db()
        limit = max(1, min(int(request.args.get('limit', 50)), 200))
        wanted = [name.strip() for name in (request.args.get('event_type') or '').split(',')]
        events = list_order_events(db, order_id, [name for name in wanted if name], limit)
        return jsonify({'success': True, 'events': events})
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 화면이 읽을 수 있는 답을 준다
        log_handled_exception()
        return jsonify({'success': False, 'message': '주문 기록을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
def api_order_field_changes(order_id: int):
    """주문에서 바뀐 칸을 저장 한 번마다 모아 돌려준다."""
    try:
        answer, status = read_field_changes(get_db(), order_id, session.get('user_id'))
        return jsonify(answer), status
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 화면이 읽을 수 있는 답을 준다
        log_handled_exception()
        return jsonify({'success': False, 'error': '서버에서 문제가 생겼습니다. 잠시 뒤 다시 해 주세요.'}), 500
