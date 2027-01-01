"""도면 담당 지정의 주소. 저장(commit)과 되감기는 여기서 한다."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import HTTPException

from foms.areas.drawing_confirm.service.revision import Refusal, is_drawing_team
from foms.areas.drawing_handoff.service.draftsman import (
    assign_batch,
    assign_one,
    find_batch,
    find_draftsmen,
    why_not_assign,
)
from foms.core.auth import get_user_by_id, login_required
from foms.core.cache import DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS, invalidate_dashboard_families
from foms.core.db import get_db
from foms.core.order_doc import lock_order_row
from foms.services.error_logging import log_handled_exception

_NOT_ASSIGNED = "도면 담당자를 지정하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _refused(message: str, status: int) -> ResponseReturnValue:
    """거절하는 답."""
    return jsonify({'success': False, 'message': message}), status


def _batch_done(done: int, failed: list[str], names: str) -> ResponseReturnValue:
    """한꺼번에 지정하고 나서 보내는 답."""
    message = f'{done}건의 주문에 담당자가 지정되었습니다: {names}'
    if failed:
        message += f' (실패: {len(failed)}건)'
    return jsonify({
        'success': True,
        'message': message,
        'success_count': done,
        'failed_count': len(failed),
        'failed_orders': failed
    })


@login_required
def api_orders_batch_assign_draftsman() -> ResponseReturnValue:
    """여러 주문에 도면 담당을 한꺼번에 지정한다. 관리자와 도면팀만 할 수 있다."""
    db = None
    try:
        data = request.get_json() or {}
        order_ids = data.get('order_ids', [])
        user_ids = data.get('user_ids', [])
        if not order_ids:
            return _refused('주문을 선택해주세요.', 400)
        if not user_ids:
            return _refused('담당자를 선택해주세요.', 400)
        db = get_db()
        user_id = session.get('user_id')
        user = get_user_by_id(user_id)
        if not user:
            return _refused('사용자를 찾을 수 없습니다.', 401)
        if user.role != 'ADMIN' and not is_drawing_team(user):
            return _refused('도면 담당자 지정 권한이 없습니다. (관리자/도면팀만 가능)', 403)
        found = find_batch(db, order_ids, user_ids)
        if isinstance(found, Refusal):
            return _refused(found.message, found.status)
        orders, users = found
        names = ", ".join([u.name for u in users])
        done, failed = assign_batch(db, orders, users, user_ids, user, user_id, names)
        db.commit()
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
        return _batch_done(done, failed, names)
    except Exception:  # noqa: BLE001 — 무엇이 나도 되감고 500 으로 답한다
        if db:
            db.rollback()
        log_handled_exception()
        return _refused(_NOT_ASSIGNED, 500)


@login_required
def api_order_assign_draftsman(order_id: int) -> ResponseReturnValue:
    """주문 하나에 도면 담당을 지정한다. 본문이 JSON 이 아니거나 깨졌으면 500 으로 답한다."""
    try:
        data = request.get_json() or {}
    except HTTPException:
        log_handled_exception("assign-draftsman")
        return _refused(_NOT_ASSIGNED, 500)
    return assign_draftsman_from_payload(order_id, data, session.get('user_id'))


def assign_draftsman_from_payload(order_id: int, data: dict[str, Any], user_id: int | None) -> ResponseReturnValue:
    """주문 하나에 도면 담당을 지정한다. 여러 사람을 지정할 수 있다.

    지금 주소와 승인을 기다렸다 하는 실행기가 함께 부른다. 로그인과 주문을 고칠 권한은 부르는 쪽이 먼저 본다.

    Args:
        order_id: 주문 번호.
        data: 요청 본문(``user_ids`` · ``emergency_override`` · ``override_reason``).
        user_id: 지정하는 사람의 번호.
    """
    try:
        user_ids = data.get('user_ids', [])
        override = data.get('emergency_override', False)
        override_reason = str(data.get('override_reason', '') or '').strip()
        if not user_ids:
            return _refused('담당자를 선택해주세요.', 400)
        db = get_db()
        order = lock_order_row(db, order_id)  # 저장하는 중인 전달 · 고객컨펌을 기다렸다가 그 뒤의 문서를 읽는다
        if not order:
            return _refused('주문을 찾을 수 없습니다.', 404)
        user = get_user_by_id(user_id)
        if not user:
            return _refused('사용자를 찾을 수 없습니다.', 401)
        refusal = why_not_assign(user, order, override, override_reason)
        if refusal:
            return _refused(refusal.message, refusal.status)
        users = find_draftsmen(db, user_ids)
        if isinstance(users, Refusal):
            return _refused(users.message, users.status)
        names = assign_one(
            db, order, order_id, users, user_ids, user, user_id, override=override, override_reason=override_reason)
        db.commit()
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
        return jsonify({'success': True, 'message': f'도면 담당자가 지정되었습니다: {names}'})
    except Exception:  # noqa: BLE001 — 무엇이 나도 500 으로 답한다
        log_handled_exception("assign-draftsman")
        return _refused(_NOT_ASSIGNED, 500)
