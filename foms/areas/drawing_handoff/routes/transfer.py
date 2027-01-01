"""도면 전달과, 수정 요청에 붙일 파일을 올리는 주소."""

from __future__ import annotations

import logging
from typing import Any

from flask import jsonify, request, session
from flask.typing import ResponseReturnValue
from sqlalchemy.orm import Session

from foms.areas.drawing_as.service.drawing import is_as_drawing_stage
from foms.areas.drawing_confirm.service.revision_files import is_revision_reference_key
from foms.areas.drawing_handoff.queries.transfer import add_file_log, find_order
from foms.areas.drawing_handoff.service.transfer import perform_drawing_transfer
from foms.areas.drawing_handoff.service.transfer_sheets import collect_sheets, document_change
from foms.areas.drawing_wizard.service.blank_sheet import NO_SHEET_TO_SEND_MESSAGE
from foms.areas.drawing_wizard.service.pending_versions import delete_stale_version_files, transfer_pending_as
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.files import file_download_url, file_view_url, get_storage
from foms.core.order_doc import lock_order_row
from foms.services.erp_permissions import erp_edit_required
from foms.services.error_logging import log_handled_exception
from foms.services.partners.item_options import ItemOptionsError, prepare_review_options
from models import Order

logger = logging.getLogger(__name__)


def _refused(message: str, status: int) -> ResponseReturnValue:
    """거절하는 답."""
    return jsonify({'success': False, 'message': message}), status


def _send(db: Session, order: Order, order_id: int, data: dict[str, Any]) -> ResponseReturnValue:
    """잠근 주문의 도면을 보낸다. 거절할 때 되감는 것은 처음에 건 잠금을 푸는 것이다."""
    user, user_id = get_user_by_id(session.get('user_id')), session.get('user_id')
    sheet_ids = [str(x) for x in (data.get('pending_sheet_ids') or []) if str(x)]
    if sheet_ids and is_as_drawing_stage(order):   # 시공이 끝난 주문은 AS 도면으로 보낸다. 최종 도면은 그대로다
        return transfer_pending_as(
            db, order, user, data.get('note', ''), if_match=request.headers.get("If-Match"),
            idempotency_key=request.headers.get("Idempotency-Key"))
    sheets = collect_sheets(order, sheet_ids, list(data.get('files') or []), data.get('sheet_targets'))
    if sheets is None:
        db.rollback()
        return _refused(NO_SHEET_TO_SEND_MESSAGE, 400)
    try:
        review = prepare_review_options(db, order, data.get('partner_options'))
    except ItemOptionsError as exc:
        db.rollback()
        return _refused(str(exc), 400)
    payload, status = perform_drawing_transfer(
        db, order, order_id, user, user_id,
        note=data.get('note', ''), mode=data.get('mode') or '', files=sheets.files,
        is_retransfer=bool(data.get('is_retransfer')),
        replace_target_key=data.get('replace_target_key') or '',
        replace_target_keys=data.get('replace_target_keys') or [],
        emergency_override=bool(data.get('emergency_override')), override_reason=data.get('override_reason') or '',
        prepare_structured=document_change(order_id, user, user_id, sheets, review),
        ack_worked=data.get('ack_worked'), ack_order_made=bool(data.get('ack_order_made')),
        sheet_factories=data.get('sheet_factories'), keep_current=bool(data.get('keep_current')),
        item_links=data.get('item_links'))
    if payload.get('success') and sheets.stale_keys:
        delete_stale_version_files(sheets.stale_keys)   # 저장한 뒤에만 지운다
    return jsonify(payload), status


@login_required
def api_order_transfer_drawing(order_id: int) -> ResponseReturnValue:
    """도면을 보낸다. 주문 단계는 바꾸지 않는다."""
    db = None
    try:
        data = request.get_json() or {}
        db = get_db()
        # 처음 읽을 때부터 잠근다. 그래야 검사와 계산이 저장할 때까지 맞는다.
        order = lock_order_row(db, order_id)
        if not order:
            return _refused('주문을 찾을 수 없습니다.', 404)
        return _send(db, order, order_id, data)
    except Exception:  # noqa: BLE001 — 무엇이 나도 되감고 500 으로 답한다
        log_handled_exception("transfer-drawing")
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:  # noqa: BLE001 — 되감기까지 막혀도 답은 준다
                logger.warning("transfer-drawing: rollback failed: %s", rb_err, exc_info=True)
        return _refused("도면을 전달하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


def _uploaded(order: Order, storage: Any, key: str, filename: str) -> ResponseReturnValue:
    """올린 기록을 남기고, 화면이 보여 줄 파일 정보를 준다."""
    file_type = storage.get_file_type(filename)
    if file_type not in ('image', 'video'):
        file_type = 'file'
    add_file_log(order, session.get('user_id'), filename, key)
    return jsonify({
        'success': True,
        'file': {
            'key': key,
            'filename': filename,
            'file_type': file_type,
            'view_url': file_view_url(key),
            'download_url': file_download_url(key),
        }
    })


@login_required
@erp_edit_required
def api_drawing_gateway_upload(order_id: int) -> ResponseReturnValue:
    """수정 요청에 붙일 파일을 서버로 올린다. 도면 목록에는 넣지 않는다."""
    try:
        if 'file' not in request.files:
            return _refused('파일이 없습니다.', 400)
        file = request.files['file']
        if not file or not file.filename:
            return _refused('파일명이 없습니다.', 400)
        order = find_order(get_db(), order_id)
        if not order:
            return _refused('주문을 찾을 수 없습니다.', 404)
        storage = get_storage()
        result = storage.upload_file(file, file.filename, f"orders/{order_id}/drawing_gateway/revisions")
        if not result.get('success'):
            return _refused('파일 업로드 실패', 500)
        return _uploaded(order, storage, result.get('key'), file.filename)
    except Exception:  # noqa: BLE001 — 무엇이 나도 500 으로 답한다
        log_handled_exception("drawing-gateway/upload")
        return _refused("파일을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


@login_required
@erp_edit_required
def api_drawing_gateway_complete(order_id: int) -> ResponseReturnValue:
    """브라우저가 저장소에 바로 올린 파일이 정말 있는지 보고 파일 정보를 준다."""
    try:
        data = request.get_json(silent=True) or {}
        key, filename = data.get('key'), data.get('filename')
        if not key or not filename:
            return _refused('key, filename 필수가 필요합니다.', 400)
        # 자리 전체를 본다. 글자가 들어 있는지만 보면 남의 주문 파일을 가리킬 수 있다.
        if not is_revision_reference_key(order_id, key):
            return _refused('유효하지 않은 key 경로입니다.', 400)
        storage = get_storage()
        if not storage.object_exists(key):
            return _refused('업로드된 파일을 찾을 수 없습니다. 먼저 PUT으로 업로드하세요.', 404)
        order = find_order(get_db(), order_id)
        if not order:
            return _refused('주문을 찾을 수 없습니다.', 404)
        return _uploaded(order, storage, key, filename)
    except Exception:  # noqa: BLE001 — 무엇이 나도 500 으로 답한다
        log_handled_exception("drawing-gateway/complete")
        return _refused("파일을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)
