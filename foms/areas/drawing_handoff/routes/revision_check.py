"""수정 요청 반영 표시와 주문 바뀜 확인의 주소. 저장(commit)과 되감기는 여기서 한다."""

from __future__ import annotations

import logging

from flask import jsonify, request, session
from flask.typing import ResponseReturnValue
from sqlalchemy.orm import Session

from foms.areas.drawing_confirm.service.revision import Refusal
from foms.areas.drawing_handoff.queries.revision_check import lock_living_order
from foms.areas.drawing_handoff.service.revision_check import read_check, save_change_ack, save_check
from foms.core.auth import get_user_by_id, login_required
from foms.core.cache import DASHBOARD_FAMILY_DRAWING, invalidate_dashboard_families
from foms.core.db import get_db
from foms.services.erp_policy import is_drawing_workbench_participant
from models import Order, User

logger = logging.getLogger(__name__)


def _refused(message: str, status: int) -> ResponseReturnValue:
    """거절하는 답."""
    return jsonify({'success': False, 'message': message}), status


def _order_and_user(db: Session, order_id: int) -> tuple[Order, User] | Refusal:
    """잠근 주문과 지금 누른 사람. 하나라도 없으면 거절하는 답."""
    order = lock_living_order(db, order_id)
    if order is None:
        return Refusal('주문을 찾을 수 없습니다.', 404)
    user = get_user_by_id(session.get('user_id'))
    if not user:
        return Refusal('사용자를 찾을 수 없습니다.', 401)
    return order, user


@login_required
def api_order_request_revision_check(order_id: int) -> ResponseReturnValue:
    """도면팀이 수정 요청을 도면에 반영했다고 표시하거나 표시를 푼다."""
    db = None
    try:
        data = request.get_json(silent=True) or {}
        ask = read_check(data)
        if isinstance(ask, Refusal):
            return _refused(ask.message, ask.status)
        db = get_db()
        found = _order_and_user(db, order_id)
        if isinstance(found, Refusal):
            return _refused(found.message, found.status)
        order, user = found
        if not is_drawing_workbench_participant(user, order):
            return _refused('권한이 없습니다. (도면 담당자 또는 도면팀만 가능)', 403)
        refusal = save_check(db, order, order_id, ask, data, user, session.get('user_id'))
        if refusal:
            return _refused(refusal.message, refusal.status)
        db.commit()
        done = '저장되었습니다.' if ask.checked else '해제되었습니다.'
        return jsonify({'success': True, 'message': f'요청 반영 체크가 {done}'})
    except Exception as e:
        if db is not None:
            db.rollback()
        logger.exception("Request Revision Check Error: %s", e)
        return _refused("요청 반영 체크를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


@login_required
def api_ack_drawing_order_change(order_id: int) -> ResponseReturnValue:
    """도면 작업실에서 바뀐 주문을 확인했다고 누른다. 도면 작업에 참여하는 사람과 관리자만 할 수 있다."""
    db = get_db()
    try:
        found = _order_and_user(db, order_id)
        if isinstance(found, Refusal):
            return _refused(found.message, found.status)
        order, user = found
        if not is_drawing_workbench_participant(user, order) and user.role != 'ADMIN':
            return _refused('도면 작업 참여자만 확인할 수 있습니다.', 403)
        changed, acked_at = save_change_ack(db, order, order_id, user, session.get('user_id'))
        if changed:
            db.commit()
            invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING)
        else:
            db.rollback()
        return jsonify({'success': True, 'acked': changed, 'acked_by_name': user.name or '', 'acked_at': acked_at})
    except Exception as e:
        db.rollback()
        logger.exception("ack drawing order-change failed: %s", e)
        return _refused("확인 표시를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)
