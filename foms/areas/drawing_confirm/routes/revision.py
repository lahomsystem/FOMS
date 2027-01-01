"""도면 수정 요청 · 고치기 · 취소의 주소.

저장(commit)과 되감기는 여기서 한다. 폰 알림과 실시간 알림은 저장한 뒤에 보낸다.
"""

from __future__ import annotations

import logging

from flask import jsonify, request, session
from flask.typing import ResponseReturnValue
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from foms.areas.drawing_confirm.queries.revision import lock_living_order
from foms.areas.drawing_confirm.service.revision import Refusal
from foms.areas.drawing_confirm.service.revision_cancel import (
    read_cancel_reason,
    save_revision_cancel,
    tell_revision_cancel,
)
from foms.areas.drawing_confirm.service.revision_edit import EditError, parse_revision_edit_body
from foms.areas.drawing_confirm.service.revision_edit_save import save_revision_edit, tell_revision_edit
from foms.areas.drawing_confirm.service.revision_request import (
    read_revision_request,
    save_revision_request,
    tell_revision_request,
)
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.order_doc import RevisionError
from foms.services.erp_permissions import erp_edit_required
from models import Order, User

logger = logging.getLogger(__name__)


def _refused(refusal: Refusal) -> ResponseReturnValue:
    """수정 요청과 취소의 거절 답."""
    body = {'success': False, 'message': refusal.message}
    if refusal.code is not None:
        body.update(code=refusal.code, error=refusal.code)
    return jsonify(body), refusal.status


def _edit_refused(message: str, status: int, error: str, **more: str) -> ResponseReturnValue:
    """고치기의 거절 답."""
    return jsonify({'success': False, 'data': None, 'error': error, 'message': message, **more}), status


def _order_and_user(db: Session, order_id: int, nobody: str) -> tuple[Order, User] | Refusal:
    """잠근 주문과 로그인한 사람. 사람을 찾지 못하면 ``nobody`` 로 답한다."""
    order = lock_living_order(db, order_id)
    if order is None:
        return Refusal('주문을 찾을 수 없습니다.', 404)
    user = get_user_by_id(session.get('user_id'))
    return (order, user) if user else Refusal(nobody, 401)


@login_required
@erp_edit_required
def api_order_request_revision(order_id: int) -> ResponseReturnValue:
    """영업 담당자가 도면을 고쳐 달라고 요청한다. 도면을 여러 장 고를 수 있다."""
    try:
        data = request.get_json(silent=True) or {}
        asked = read_revision_request(order_id, data if isinstance(data, dict) else {})
        if isinstance(asked, Refusal):
            return _refused(asked)
        db = get_db()
        found = _order_and_user(db, order_id, '사용자를 찾을 수 없습니다.')
        if isinstance(found, Refusal):
            return _refused(found)
        order, user = found
        saved = save_revision_request(db, order, order_id, asked, user, session.get('user_id'))
        if isinstance(saved, Refusal):
            return _refused(saved)
        db.commit()
        tell_revision_request(db, order, order_id, saved, user)
        return jsonify({'success': True, 'message': '도면 수정 요청이 전송됐어요.'})
    except Exception as e:
        db.rollback()
        logger.exception("Request Revision Error: %s", e)
        return jsonify({'success': False, 'message': '도면 수정 요청을 보내지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
@erp_edit_required
def api_order_edit_revision_request(order_id: int) -> ResponseReturnValue:
    """도면팀이 반영을 확인하기 전에 수정 요청을 고친다. 보내지 않은 칸은 그대로 둔다."""
    db = None
    try:
        data = request.get_json(silent=True) or {}
        parsed, wrong = parse_revision_edit_body(order_id, data)
        if wrong:
            return _edit_refused(wrong.message, wrong.status, wrong.code, code=wrong.code)
        db = get_db()
        order = lock_living_order(db, order_id)
        if order is None:
            return _edit_refused('주문을 찾을 수 없습니다.', 404, 'ORDER_NOT_FOUND')
        user = get_user_by_id(session.get('user_id'))
        if not user:
            return _edit_refused('사용자를 찾을 수 없습니다.', 401, 'USER_NOT_FOUND')
        saved = save_revision_edit(db, order, order_id, parsed, data, user)
        if isinstance(saved, EditError):
            return _edit_refused(saved.message, saved.status, saved.code, code=saved.code)
        db.commit()
        tell_revision_edit(db, order_id, saved, user)
        return jsonify({'success': True, 'data': {'request': saved.entry}, 'error': None})
    except (RevisionError, SQLAlchemyError) as e:
        # 저장하다 생기는 오류만 여기서 답한다. 나머지는 앱의 오류 답으로 나간다.
        if db is not None:
            db.rollback()
        logger.exception("Edit Revision Request Error: %s", e)
        if isinstance(e, RevisionError):
            return _edit_refused('다른 사람이 방금 이 주문을 바꿨습니다. 새로고침 후 다시 시도하세요.', 409, 'REVISION_CONFLICT')
        return _edit_refused('수정요청을 고치지 못했습니다.', 500, 'INTERNAL_ERROR')


@login_required
def api_order_cancel_revision_request(order_id: int) -> ResponseReturnValue:
    """영업 담당자나 관리자가 수정 요청을 취소한다. 도면은 요청하기 전 상태로 돌아간다."""
    db = None
    try:
        reason = read_cancel_reason(request.get_json(silent=True) or {})
        db = get_db()
        found = _order_and_user(db, order_id, '사용자 정보를 찾을 수 없습니다.')
        if isinstance(found, Refusal):
            return _refused(found)
        order, user = found
        saved = save_revision_cancel(db, order, order_id, reason, user, session.get('user_id'))
        if isinstance(saved, Refusal):
            return _refused(saved)
        db.commit()
        tell_revision_cancel(db, order, order_id, saved, user)
        status_label = '확정 완료' if saved.status == 'CONFIRMED' else '확정 대기'
        return jsonify({'success': True, 'message': f'수정 요청이 취소됐어요. ({status_label} 상태로 복귀)'})
    except Exception as e:
        if db is not None:
            db.rollback()
        logger.exception("Cancel Revision Request Error: %s", e)
        return jsonify({'success': False, 'message': '도면 수정 요청을 취소하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
