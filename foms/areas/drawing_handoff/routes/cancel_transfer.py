"""도면 전달 취소의 주소. 저장(commit)과 되감기는 여기서 한다."""

from __future__ import annotations

import copy

from flask import jsonify, session
from flask.typing import ResponseReturnValue

from foms.areas.drawing_confirm.service.revision import Refusal
from foms.areas.drawing_handoff.service.cancel_transfer import CancelPlan, can_cancel_transfer, plan_cancel
from foms.areas.drawing_handoff.service.cancel_transfer_save import save_cancel, tell_cancel
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.order_doc import lock_order_row
from foms.services.error_logging import log_handled_exception


def _refused(message: str, status: int) -> ResponseReturnValue:
    """거절하는 답."""
    return jsonify({'success': False, 'message': message}), status


def _done_message(plan: CancelPlan, deleted: int) -> str:
    """취소하고 나서 보여 주는 글."""
    label = '확정 상태' if plan.final else '수정 요청 상태' if plan.status == 'RETURNED' else '작업중 상태'
    return f'도면 전달이 취소되었습니다. ({label}로 복귀, 신규 업로드 파일 {deleted}개 회수 — 7일 뒤 삭제)'


@login_required
def api_order_cancel_transfer(order_id: int) -> ResponseReturnValue:
    """마지막 도면 전달을 취소한다. 그 전달이 새로 올린 파일만 거둬들이고 전달하기 전 모습으로 돌린다."""
    db = None
    try:
        db = get_db()
        order = lock_order_row(db, order_id)
        if not order:
            return _refused('주문을 찾을 수 없습니다.', 404)
        s_data = copy.deepcopy(order.structured_data or {})
        user = get_user_by_id(session.get('user_id'))
        if not user:
            return _refused('사용자 정보를 찾을 수 없습니다.', 401)
        if not can_cancel_transfer(user, order, s_data):
            return _refused('권한이 없습니다. (관리자/지정 도면담당/마지막 전달 실행자만 가능)', 403)
        plan = plan_cancel(s_data)
        if isinstance(plan, Refusal):
            return _refused(plan.message, plan.status)
        if plan.leaves_nothing:
            db.rollback()
            return _refused('전달을 취소하면 남는 도면이 없어요. 전달 취소 대신 고친 도면을 다시 보내 주세요.', 409)
        saved = save_cancel(db, order, order_id, s_data, plan, user, session.get('user_id'))
        db.commit()
        tell_cancel(db, order, order_id, saved)
        return jsonify({'success': True, 'message': _done_message(plan, saved.deleted)})
    except Exception:  # noqa: BLE001 — 무엇이 나도 되감고 500 으로 답한다
        log_handled_exception("cancel-transfer")
        if db is not None:
            db.rollback()
        return _refused("도면 전달을 취소하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)
