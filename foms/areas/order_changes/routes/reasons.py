"""바꾼 까닭을 고르고 적고 세는 주소."""

from flask import jsonify, request, session

from foms.areas.order_changes.service.reasons import REASON_CODES, REASON_OTHER, reason_label, reason_stats
from foms.areas.order_changes.service.set_reason import set_change_reason
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


@login_required
@role_required(['ADMIN'])
def api_change_reason_stats():
    """최근 며칠 동안 어떤 까닭이 몇 번 적혔는지 센다.

    ``skipped`` 는 까닭을 물었는데 적지 않은 저장의 수다. 묻는 때가 지나치거나 화면이 불편하면
    이 수가 먼저 커진다.
    """
    try:
        days = max(1, min(request.args.get('days', 30, type=int) or 30, 365))
        return jsonify({'success': True, 'data': reason_stats(get_db(), days=days)})
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 화면이 읽을 수 있는 답을 준다
        log_handled_exception()
        return jsonify({'success': False, 'error': '서버에서 문제가 생겼습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
def api_change_reason_codes():
    """고를 수 있는 까닭의 목록을 돌려준다. 화면은 목록을 따로 적어 두지 않고 여기서 받는다."""
    return jsonify({'success': True, 'data': {'codes': [
        {'code': code, 'label': reason_label(code), 'note_required': code == REASON_OTHER}
        for code in REASON_CODES
    ]}})


@login_required
def api_set_order_change_reason(order_id: int):
    """이미 끝난 저장 한 번에 바꾼 까닭을 붙인다. 까닭을 적지 않아도 저장은 그대로 남는다."""
    try:
        answer, status = set_change_reason(
            get_db(), order_id, session.get('user_id'), lambda: request.get_json(silent=True) or {})
        return jsonify(answer), status
    except Exception:  # noqa: BLE001 — 무엇이 잘못돼도 화면이 읽을 수 있는 답을 준다
        log_handled_exception()
        return jsonify({'success': False, 'error': '서버에서 문제가 생겼습니다. 잠시 뒤 다시 해 주세요.'}), 500
