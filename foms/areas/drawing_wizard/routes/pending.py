"""보내기 전 임시본과 지난 판을 다루는 주소."""

import copy
import json
import logging
from typing import Any

from flask import Response, jsonify, request, session

from foms.areas.drawing_as.service.drawing import is_as_drawing_stage
from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_handoff.service.transfer import perform_drawing_transfer
from foms.areas.drawing_handoff.service.transfer_plan import pending_send_mode
from foms.areas.drawing_wizard.queries.common import load_order
from foms.areas.drawing_wizard.routes.common import audit_wizard
from foms.areas.drawing_wizard.routes.state import MSG_FORBIDDEN, MSG_NOT_FOUND
from foms.areas.drawing_wizard.service.blank_sheet import NO_SHEET_TO_SEND_MESSAGE, blank_sheet_ids
from foms.areas.drawing_wizard.service.common import (
    can_save_wizard,
    load_structured_data,
    lock_active_order,
    write_structured,
)
from foms.areas.drawing_wizard.service.pending_delete import remove_pending_sheet
from foms.areas.drawing_wizard.service.pending_versions import (
    alive_pending_list,
    current_sigs,
    delete_stale_version_files,
    pending_list,
    stage_pending_snapshot,
    transfer_pending_as,
    versions_prefix,
)
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.files import get_storage
from foms.services.error_logging import log_handled_exception

logger = logging.getLogger(__name__)

DRAWING_WIZARD_PENDING_DELETE_POLICY_ID = 'DRAWING_WIZARD_PENDING_DELETE'


@login_required
def api_get_drawing_wizard_pending(order_id):
    """보내기 전 임시본 목록과 지금 전달본의 그림 지문을 준다. 로그인하면 볼 수 있다."""
    db = get_db()
    order = load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': MSG_NOT_FOUND}), 404
    sd = load_structured_data(order)
    return jsonify({'success': True, 'data': {'pending': pending_list(sd), 'current': current_sigs(sd)}})


def saver_or_refusal(order: Any) -> tuple[Any, tuple[Response, int] | None]:
    """``(지금 사용자, 거절 답)``. 주문이 있고 이 사람이 도면을 저장할 수 있으면 거절 답은 None 이다."""
    if not order:
        return None, (jsonify({'success': False, 'message': MSG_NOT_FOUND}), 404)
    user = get_user_by_id(session.get('user_id'))
    if can_save_wizard(user, order):
        return user, None
    return user, (jsonify({'success': False, 'message': MSG_FORBIDDEN}), 403)


@login_required
def api_delete_drawing_wizard_pending(order_id: int, sheet_id: str):
    """보내기 전 임시본 한 장을 지운다. 그리던 그림은 시트에 그대로 남는다.

    문서에서 빼는 것과 파일 삭제 예약을 한 번에 저장한다. 파일은 뒤에서 도는 일꾼이 지운다.
    지울 파일은 화면이 보낸 값이 아니라 주문 문서에 적힌 자리로만 정한다.
    """
    db = None
    try:
        db = get_db()
        # 처음 읽을 때부터 주문을 잠근다. 그 사이 다른 사람이 저장한 것을 덮어쓰지 않는다.
        order = lock_active_order(db, order_id)
        current_user, refused = saver_or_refusal(order)
        if refused:
            return refused

        sd = copy.deepcopy(order.structured_data or {})
        deleted = remove_pending_sheet(db, sd, order_id, sheet_id, current_user.id)
        if deleted is None:
            return jsonify({'success': False, 'message': '삭제할 저장 도면이 없습니다.'}), 404
        deleted_key, pending_id = deleted
        write_structured(db, order_id, current_user.id, DRAWING_WIZARD_PENDING_DELETE_POLICY_ID,
                          {'sheet_id': str(sheet_id)}, sd)
        audit_wizard(order, "DRAWING_WIZARD_PENDING_DELETED", note=str(sheet_id),
                      extra={"sheet_id": str(sheet_id), "deleted_key": deleted_key})
        db.commit()

        return jsonify({'success': True, 'data': {
            'sheet_id': sheet_id, 'deleted_key': deleted_key, 'pending_id': pending_id}})
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("pending delete rollback failed: %s", rb_err, exc_info=True)
        logger.exception("drawing-wizard pending delete failed: %s", e)
        return jsonify({
            'success': False,
            'error': 'internal_error',
            'message': '저장한 도면을 지우지 못했습니다. 잠시 뒤 다시 해 주세요.',
        }), 500


def _send_pending(db: Any, order: Any, order_id: int, current_user: Any,
                  data: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """임시본을 최종 도면으로 보내고 ``(답, 상태 번호)`` 를 준다. 보낸 시트는 지난 판을 남기고 임시본에서 뺀다."""
    mode = (data.get('mode') or '').upper()
    if mode not in ('APPEND', 'REPLACE_ALL'):
        mode = ''

    sd_now = load_structured_data(order)
    mode = pending_send_mode(mode, effective_drawing_status(sd_now, default='PENDING'))
    pending_items = alive_pending_list(sd_now)
    if not pending_items:
        return {'success': False, 'message': '전달할 대기 도면이 없습니다.'}, 400
    # 그림 없는 빈 시트는 서버가 한 번 더 뺀다. 시트를 못 찾으면 빼지 않는다.
    blank = blank_sheet_ids(sd_now, [p['sheet_id'] for p in pending_items])
    pending_items = [p for p in pending_items if p['sheet_id'] not in blank]
    if not pending_items:
        db.rollback()   # 처음 읽을 때 건 잠금을 푼다
        return {'success': False, 'message': NO_SHEET_TO_SEND_MESSAGE}, 400

    files = [{'key': p['key'], 'filename': p['filename'], 'sheet_id': p['sheet_id'], 'sig': p.get('sig') or ''}
             for p in pending_items]
    # 빈 시트를 뺐으면 보낸 시트만 임시본에서 뺀다. 빈 시트의 그림은 그대로 남는다. 안 뺐으면 모두 비운다.
    snapshot_ids = [p['sheet_id'] for p in pending_items] if blank else None
    stale_keys: list = []
    payload, status = perform_drawing_transfer(
        db, order, order_id, current_user, session.get('user_id'),
        note=data.get('note') or '', mode=mode, files=files,
        prepare_structured=lambda sd: stage_pending_snapshot(
            sd, order_id, current_user, sheet_ids=snapshot_ids, stale_keys=stale_keys),
        # 생산 · 시공 단계에서 보내기 전에 물어본 도면 목록과 시공 대기 확인
        ack_worked=data.get('ack_worked'), ack_order_made=bool(data.get('ack_order_made')),
        sheet_factories=data.get('sheet_factories'),   # 바로 반영 창에서 함께 고른 공장
    )
    if not payload.get('success'):
        return payload, status
    delete_stale_version_files(stale_keys)  # 커밋한 뒤에만 지운다

    count = len(files)
    return {
        'success': True,
        'data': {'count': count, 'message': payload.get('message') or f'{count}장 전달됨',
                 'changed': payload.get('changed')},
    }, 200


@login_required
def api_post_drawing_wizard_transfer_pending(order_id):
    """보내기 전 임시본을 한꺼번에 담당자에게 보낸다.

    화면은 ``{note, mode}`` 를 보낸다. ``mode`` 는 APPEND(더하기)나 REPLACE_ALL(모두 바꾸기)이고,
    없으면 보낸 시트의 옛 도면만 바꾼다. 시공이 끝난 주문이면 최종 도면이 아니라 AS 도면으로 보낸다.
    """

    db = None
    try:
        db = get_db()
        # 처음 읽을 때부터 주문을 잠근다. 그 사이 다른 사람이 저장한 것을 덮어쓰지 않는다.
        order = lock_active_order(db, order_id)
        current_user, refused = saver_or_refusal(order)
        if refused:
            return refused

        data = request.get_json(silent=True) or {}
        note = data.get('note') or ''
        if is_as_drawing_stage(order):
            payload, status = transfer_pending_as(
                db, order, current_user, note, if_match=request.headers.get("If-Match"),
                idempotency_key=request.headers.get("Idempotency-Key"))
        else:
            payload, status = _send_pending(db, order, order_id, current_user, data)
        return jsonify(payload), status
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("transfer-pending rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard transfer-pending failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': '도면을 전달하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@login_required
def api_get_drawing_wizard_versions(order_id):
    """저장된 지난 판 목록을 준다. 로그인하면 볼 수 있다."""
    db = get_db()
    order = load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': MSG_NOT_FOUND}), 404
    sd = load_structured_data(order)
    dw = sd.get('drawing_wizard')
    versions = dw.get('versions') if isinstance(dw, dict) else None
    if not isinstance(versions, list):
        versions = []
    return jsonify({'success': True, 'data': {'versions': versions}})


@login_required
def api_get_drawing_wizard_version_content(order_id):
    """지난 판 파일 하나(시트 한 장)의 내용을 준다.

    ``key`` 는 그 주문의 지난 판 폴더 안에 있는 것만 받는다. 읽기만 하므로 저장 권한은 묻지 않는다.
    """
    key = request.args.get('key') or ''
    if not key:
        return jsonify({'success': False, 'message': '버전 키가 없습니다.'}), 400
    if '..' in key or key.startswith('/'):
        return jsonify({'success': False, 'message': '비정상적인 경로입니다.'}), 400
    if not key.startswith(versions_prefix(order_id)):
        return jsonify({'success': False, 'message': '버전 키 경로가 올바르지 않습니다.'}), 400

    db = get_db()
    order = load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': MSG_NOT_FOUND}), 404

    storage = get_storage()
    raw = storage.read_file_bytes(key)
    if raw is None:
        return jsonify({'success': False, 'message': '버전 파일을 찾을 수 없습니다.'}), 404
    try:
        sheet = json.loads(raw.decode('utf-8'))
    except (ValueError, TypeError, UnicodeDecodeError):
        log_handled_exception("도면 지난 판 읽기")
        return jsonify({'success': False, 'message': '버전 파일을 해석할 수 없습니다.'}), 500
    return jsonify({'success': True, 'data': {'sheet': sheet}})
