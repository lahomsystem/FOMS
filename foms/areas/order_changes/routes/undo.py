"""바꾼 것을 되돌리는 주소."""

from flask import jsonify, request, session

from foms.areas.order_changes.service.restore_change import restore_change
from foms.areas.order_changes.service.undo_event import undo_event
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


@login_required
def api_compensate_change_event(order_id, event_id):
    """주문에 있었던 일 하나를 되돌린다. 되돌리는 법을 정해 둔 종류만 되고, 고칠 칸은 요청이 고를 수 없다."""
    try:
        data = request.get_json() or {}
        reason = data.get('reason', '').strip()
        if not reason:
            return jsonify({'success': False, 'message': '되돌리기 사유를 입력해주세요.'}), 400
        answer, status = undo_event(get_db(), order_id, event_id, session.get('user_id'), reason)
        return jsonify(answer), status
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 쓰던 것을 되감고 화면이 읽을 수 있는 답을 준다
        db = get_db()
        db.rollback()
        log_handled_exception()
        return jsonify({'success': False, 'message': '서버에서 문제가 생겼습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
def api_restore_field_change(order_id: int, change_id: int):
    """바뀐 칸 하나를 앞의 값으로 되돌린다. 요청은 기록 번호만 주고, 어느 칸에 무엇을 적을지는 기록에서 읽는다."""
    db = get_db()
    try:
        data = request.get_json(silent=True) or {}
        reason = str(data.get('reason') or '').strip()
        if not reason:
            return jsonify({'success': False, 'error': '되돌리기 사유를 입력해주세요.'}), 400
        answer, status = restore_change(
            db, order_id, change_id, session.get('user_id'), reason,
            lambda: request.headers.get('Idempotency-Key'))
        return jsonify(answer), status
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 쓰던 것을 되감고 화면이 읽을 수 있는 답을 준다
        db.rollback()
        log_handled_exception()
        return jsonify({'success': False, 'error': '되돌리기 처리 중 오류가 발생했습니다.'}), 500
