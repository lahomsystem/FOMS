"""고객컨펌 완료의 주소. 저장(commit)과 되감기는 여기서 한다."""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import jsonify, request, session
from flask.typing import ResponseReturnValue

from foms.areas.drawing_base.service.receipt_authz import is_drawing_team_user
from foms.areas.drawing_confirm.service.receipt import (
    RECEIPT_ROUTE,
    check_receipt,
    read_receipt_request,
    save_receipt,
    tell_receipt,
)
from foms.areas.drawing_confirm.service.receipt_command import advance_receipt_stage, receipt_transition_error
from foms.areas.drawing_confirm.service.revision import Refusal
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.order_doc import RevisionError, lock_order_row
from foms.services.erp_permissions import can_edit_erp
from foms.services.orders.admin_override import admin_override_error, log_admin_override_denied
from foms.services.orders.order_transition_service import TransitionError

logger = logging.getLogger(__name__)


def receipt_edit_required(view: Callable[..., ResponseReturnValue]) -> Callable[..., ResponseReturnValue]:
    """ERP 를 고칠 수 있는 사람과 도면팀만 들인다.

    도면팀을 ERP 수정 권한에 넣으면 주문 수정까지 모두 열리므로 이 주소에서만 더한다.
    """
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> ResponseReturnValue:
        """권한을 보고 원래 주소로 넘긴다."""
        user = get_user_by_id(session.get('user_id'))
        if not (user and (can_edit_erp(user) or is_drawing_team_user(user))):
            return _refused(Refusal('고객컨펌 완료 권한이 없습니다. (관리자, 영업, CS, 도면팀만 할 수 있습니다)', 403))
        return view(*args, **kwargs)
    return wrapped


def _refused(refusal: Refusal) -> ResponseReturnValue:
    """거절하는 답."""
    code = {} if refusal.code is None else {'code': refusal.code}
    return jsonify({'success': False, **code, 'message': refusal.message}), refusal.status


@login_required
@receipt_edit_required
def api_order_confirm_drawing_receipt(order_id: int) -> ResponseReturnValue:
    """영업 담당자나 도면팀이 고객컨펌 완료를 누른다. 도면 단계였으면 고객컨펌 단계로 옮긴다."""
    db = None
    try:
        asked = read_receipt_request(request.get_json(silent=True) or {}, request.path)
        db = get_db()
        order = lock_order_row(db, order_id)
        if not order:
            return _refused(Refusal('주문을 찾을 수 없습니다.', 404))
        user = get_user_by_id(session.get('user_id'))
        if not user:
            return _refused(Refusal('사용자를 찾을 수 없습니다.', 401))
        # 관리자가 아니면서 검사를 건너뛰려 하면, 다른 까닭보다 먼저 그 권한이 없다고 답한다.
        denied = admin_override_error(user, asked.sent)
        if denied is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=denied[0].get_json().get('code'), route=RECEIPT_ROUTE, user=user)
            return denied
        ready = check_receipt(db, order, asked, user)
        if isinstance(ready, Refusal):
            return _refused(ready)
        try:
            stage_moved = advance_receipt_stage(db, order, actor_user_id=user.id, body=asked.sent)
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            code, status = receipt_transition_error(exc)
            return _refused(Refusal(str(exc), status, code))
        saved = save_receipt(db, order, asked, ready, user, stage_moved=stage_moved)
        db.commit()
        tell_receipt(db, order, saved, asked.path)
        after = '다음 단계로 이동합니다.' if stage_moved else '단계는 그대로 유지됩니다.'
        return jsonify({'success': True, 'message': f'고객컨펌 완료로 기록했습니다. {after}',
                        'new_stage': saved.next_stage, 'stage_moved': stage_moved})
    except Exception:
        logger.exception("handled exception endpoint=%s %s", request.path, "confirm-drawing-receipt")
        if db is not None:
            db.rollback()
        return jsonify({'success': False, 'message': '고객컨펌 완료를 기록하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
