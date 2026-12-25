"""도면 전달의 주소."""

import logging

from flask import jsonify, request, session

from foms.areas.drawing_as.service.drawing import is_as_drawing_stage
from foms.areas.drawing_base.service.transfer import materialize_pending_snapshot
from foms.areas.drawing_confirm.service.revision_files import is_revision_reference_key
from foms.areas.drawing_handoff.service.transfer import perform_drawing_transfer
from foms.areas.drawing_wizard.service.blank_sheet import NO_SHEET_TO_SEND_MESSAGE, blank_sheet_ids
from foms.areas.drawing_wizard.service.pending_versions import (
    delete_stale_version_files,
    stage_pending_snapshot,
    transfer_pending_as,
)
from foms.core.auth import get_user_by_id, log_access, login_required
from foms.core.db import get_db
from foms.core.files import file_download_url, file_view_url, get_storage
from foms.services.audit_message_display import describe_order_action
from foms.services.erp_permissions import erp_edit_required
from foms.services.error_logging import log_handled_exception
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import lock_order_row
from foms.services.partners.item_options import ItemOptionsError, prepare_review_options
from models import Order

logger = logging.getLogger(__name__)


@login_required
def api_order_transfer_drawing(order_id):
    """도면 전달 처리 (단계 변경 없이 전달 정보만 기록)"""
    db = None
    try:
        data = request.get_json() or {}
        db = get_db()
        # 첫 조회부터 행 잠금 — 판정·계산을 잠금 뒤 최신 값 위에서 한다(2a-1②).
        order = lock_order_row(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        current_user = get_user_by_id(session.get('user_id'))

        # 도면 마법사 [저장]본(pending) 병합 — 재업로드 없이 저장된 대기 도면을 함께 전달.
        # pending_sheet_ids 가 오면 해당 대기 시트의 {key, filename} 을 파일 목록에 병합하고,
        # 그 sheet_id 들만 스냅샷 저장 + pending 제거를 전달 쓰기에 싣는다(없으면 기존 동작 불변).
        pending_sheet_ids = [str(x) for x in (data.get('pending_sheet_ids') or []) if str(x)]
        # 완료 주문 AS 도면: 마법사 [저장] 창
        # '도면 발송'은 AS 도면 보내기로 잇는다 — 원래 최종 도면은 바뀌지 않는다(transfer-pending 과 같은 길).
        if pending_sheet_ids and is_as_drawing_stage(order):
            return transfer_pending_as(db, order, current_user, data.get('note', ''),
                                       if_match=request.headers.get("If-Match"),
                                       idempotency_key=request.headers.get("Idempotency-Key"))
        manual_files = list(data.get('files') or [])
        pending_files = []
        if pending_sheet_ids:
            wanted = set(pending_sheet_ids)
            pending_files = [
                {'key': p['key'], 'filename': p['filename'], 'sheet_id': p['sheet_id'], 'sig': p.get('sig') or ''}
                for p in materialize_pending_snapshot(order)
                if p['sheet_id'] in wanted
            ]
            # 그림 없는 빈 시트는 서버가 한 번 더 뺀다. 시트를 못 찾으면 빼지 않는다.
            blank = blank_sheet_ids(order.structured_data, [p['sheet_id'] for p in pending_files])
            if blank:
                pending_files = [p for p in pending_files if p['sheet_id'] not in blank]
                pending_sheet_ids = [x for x in pending_sheet_ids if x not in blank]
                if not pending_files and not manual_files:
                    db.rollback()   # 처음 조회에서 잡은 행 잠금을 푼다
                    return jsonify({'success': False, 'message': NO_SHEET_TO_SEND_MESSAGE}), 400
        # 저장된 대기 도면(primary)을 앞에, 직접 올린 파일(supplementary)을 뒤에 둔다.
        files = pending_files + manual_files
        stale_keys = []
        # 협력사 주문: 도면팀이 전달 창에서 고친 옵션 — 검사는 지금,
        # 쓰기는 전달 쓰기와 같은 트랜잭션(prepare_structured)에서.
        try:
            review = prepare_review_options(db, order, data.get('partner_options'))
        except ItemOptionsError as exc:
            db.rollback()
            return jsonify({'success': False, 'message': str(exc)}), 400
        prepare = None
        if pending_sheet_ids or review:
            def prepare(sd):
                if pending_sheet_ids:
                    stage_pending_snapshot(sd, order_id, current_user,
                                           sheet_ids=pending_sheet_ids, stale_keys=stale_keys)
                if review:
                    review(sd, session.get('user_id'))

        payload, status = perform_drawing_transfer(
            db, order, order_id, current_user, session.get('user_id'),
            note=data.get('note', ''),
            mode=data.get('mode') or '',
            files=files,
            is_retransfer=bool(data.get('is_retransfer')),
            replace_target_key=data.get('replace_target_key') or '',
            replace_target_keys=data.get('replace_target_keys') or [],
            emergency_override=bool(data.get('emergency_override')),
            override_reason=data.get('override_reason') or '',
            prepare_structured=prepare,
            ack_worked=data.get('ack_worked'),   # 보내기 전 확인 창에서 물어본 도면 열쇠 목록
            ack_order_made=bool(data.get('ack_order_made')),
            sheet_factories=data.get('sheet_factories'), keep_current=bool(data.get('keep_current')),
            item_links=data.get('item_links'),
        )
        if payload.get('success') and stale_keys:
            delete_stale_version_files(stale_keys)  # 커밋 뒤에만
        return jsonify(payload), status
    except Exception as e:  # noqa: BLE001 — 무엇이 나도 되감고 500 으로 답한다
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("transfer-drawing: rollback failed: %s", rb_err, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


def _audit_drawing_gateway_upload(order, filename: str, key: str) -> None:
    """도면 창구 파일 업로드 1건을 구조화 감사로 남긴다.

    이 경로는 업무 트랜잭션이 없으므로(파일만 R2 로 올리고 메타를 돌려준다) 감사 기록은
    자기 커밋으로 남긴다.

    :param order: 대상 :class:`~models.Order`.
    :param filename: 업로드된 원본 파일명.
    :param key: R2 storage key.
    """
    context = order_audit_context(order)
    log_access(
        describe_order_action(
            order_id=order.id, action="DRAWING_GATEWAY_FILE_UPLOADED",
            note=filename, **context,
        ),
        session.get('user_id'),
        action="DRAWING_GATEWAY_FILE_UPLOADED", target_type="order", target_id=int(order.id),
        detail={"filename": filename, "storage_key": key, **context},
    )


@login_required
@erp_edit_required
def api_drawing_gateway_upload(order_id):
    """도면 창구(수정요청) 파일 업로드 - 히스토리 표시용 파일만 저장."""
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': '파일이 없습니다.'}), 400
        file = request.files['file']
        if not file or not file.filename:
            return jsonify({'success': False, 'message': '파일명이 없습니다.'}), 400

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        storage = get_storage()
        folder = f"orders/{order_id}/drawing_gateway/revisions"
        result = storage.upload_file(file, file.filename, folder)
        if not result.get('success'):
            return jsonify({'success': False, 'message': '파일 업로드 실패'}), 500

        key = result.get('key')
        filename = file.filename
        file_type = storage.get_file_type(filename)
        if file_type not in ('image', 'video'):
            file_type = 'file'

        _audit_drawing_gateway_upload(order, filename, key)

        return jsonify({
            'success': True,
            'file': {
                'key': key,
                'filename': filename,
                'file_type': file_type,
                'view_url': f"/api/files/view/{key}",
                'download_url': f"/api/files/download/{key}",
            }
        })
    except Exception as e:  # noqa: BLE001 — 무엇이 나도 500 으로 답한다
        logger.warning('도면 파일 올리기 실패', exc_info=True)
        return jsonify({'success': False, 'message': str(e)}), 500


@login_required
@erp_edit_required
def api_drawing_gateway_complete(order_id):
    """Phase D: Direct R2 업로드 완료 후 파일 메타 반환 (히스토리 표시용)."""
    try:
        data = request.get_json(silent=True) or {}
        key = data.get('key')
        filename = data.get('filename')
        if not key or not filename:
            return jsonify({'success': False, 'message': 'key, filename 필수가 필요합니다.'}), 400

        # 부분 문자열 검사(`expected in key`)는 `foo/orders/<id>/drawing_gateway/…` 로 우회됐다.
        # 수정요청 저장과 같은 판정 함수 하나로 답한다(M5).
        if not is_revision_reference_key(order_id, key):
            return jsonify({'success': False, 'message': '유효하지 않은 key 경로입니다.'}), 400

        storage = get_storage()
        if not storage.object_exists(key):
            return jsonify({'success': False, 'message': '업로드된 파일을 찾을 수 없습니다. 먼저 PUT으로 업로드하세요.'}), 404

        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        file_type = storage.get_file_type(filename)
        if file_type not in ('image', 'video'):
            file_type = 'file'

        _audit_drawing_gateway_upload(order, filename, key)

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
    except Exception as e:  # noqa: BLE001 — 무엇이 나도 500 으로 답한다
        log_handled_exception("drawing-gateway/complete")
        return jsonify({'success': False, 'message': str(e)}), 500
