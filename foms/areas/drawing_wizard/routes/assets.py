"""도면 마법사의 주소."""

import io
import os
import re
from functools import partial

from flask import Response, jsonify, request, session
from werkzeug.datastructures import FileStorage

from foms.api.drawing.wizard import logger
from foms.areas.drawing_as.service.drawing import sheet_png_block_reason
from foms.areas.drawing_handoff.service.assignee_write import maybe_auto_assign_wizard_saver
from foms.areas.drawing_wizard.queries.common import _load_order
from foms.areas.drawing_wizard.queries.state import _MEASURE_PHOTO_CATEGORIES
from foms.areas.drawing_wizard.routes.common import _audit_auto_assign, _audit_wizard
from foms.areas.drawing_wizard.routes.state import _MSG_FORBIDDEN, _MSG_NOT_FOUND
from foms.areas.drawing_wizard.service.assets import _deletable_after
from foms.areas.drawing_wizard.service.common import (
    _can_save_wizard,
    _invalidate_after_auto_assign,
    _load_structured_data,
    _lock_active_order,
    _write_structured,
)
from foms.areas.drawing_wizard.service.image_margin_trim import trim_uniform_margins
from foms.areas.drawing_wizard.service.pending_versions import _clean_pending_sig
from foms.areas.drawing_wizard.service.validate import _MAX_SHEET_NAME_LEN
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_kst
from foms.services.files.cpu_offload import run_cpu
from foms.services.storage import get_storage
from foms.web.auth import get_user_by_id
from models import OrderAttachment

_MAX_ASSET_BYTES = 10 * 1024 * 1024
_ALLOWED_ASSET_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp', '.gif')

_ASSET_RAW_MIMETYPES = {
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.gif': 'image/gif',
}

# 마법사 부가 쓰기 2곳(시트 PNG 대기 등록 · 대기 삭제) — 행 잠금 + 버전 +1(2026-09-30).
DRAWING_WIZARD_SHEET_PNG_POLICY_ID = 'DRAWING_WIZARD_SHEET_PNG'


@login_required
def api_post_drawing_wizard_asset(order_id):
    """도면 마법사 이미지 에셋을 업로드하고 참조 key를 반환한다(OrderAttachment 미생성)."""
    try:
        db = get_db()
        order = _load_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        file = request.files.get('file')
        if not file or not file.filename:
            return jsonify({'success': False, 'message': '파일이 없습니다.'}), 400

        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in _ALLOWED_ASSET_EXTENSIONS:
            return jsonify({'success': False, 'message': '이미지 파일만 업로드할 수 있습니다.'}), 400

        # content_length는 신뢰 불가 → seek/tell로 실제 크기 확인.
        file.seek(0, 2)
        size = file.tell()
        file.seek(0)
        if size > _MAX_ASSET_BYTES:
            return jsonify({'success': False, 'message': '이미지 용량이 너무 큽니다(최대 10MB).'}), 400

        # 여백 트림: 스케치업 렌더 PNG 의 흰 테두리를 잘라 저장한다. 마법사는 이미지를
        # 원본 크기 상자로 놓기 때문에 여백이 그대로 선택·리사이즈 영역이 되어, 여러 장을
        # 놓으면 서로 겹쳐 잡힌다. 판정이 서지 않으면 원본을 그대로 올린다(fail-open).
        # trim=0 = 사람이 [자르기]로 고른 자리 그대로 올린다(image-crop.js) — 여기서 또 자르면 놓인 자리가 어긋난다.
        upload_source = file
        trimmed = None if request.form.get('trim') == '0' else run_cpu(partial(trim_uniform_margins, ext=ext), file.read())
        file.seek(0)
        if trimmed is not None:
            upload_source = io.BytesIO(trimmed.data)

        storage = get_storage()
        result = storage.upload_file(upload_source, file.filename, f"orders/{order_id}/drawing_wizard/assets")
        if not result.get('success'):
            return jsonify({'success': False, 'message': '파일 업로드에 실패했습니다.'}), 500

        key = result.get('key')
        audit_extra = {"filename": file.filename, "storage_key": key}
        if trimmed is not None:
            audit_extra["trimmed"] = (
                f"{trimmed.original_width}x{trimmed.original_height}"
                f"->{trimmed.width}x{trimmed.height}"
            )
        _audit_wizard(order, "DRAWING_WIZARD_ASSET_ADDED", note=file.filename,
                      extra=audit_extra, auto_commit=True)
        payload = {
            'key': key,
            'view_url': f"/api/files/view/{key}",
            'filename': file.filename,
            'trimmed': trimmed is not None,
        }
        if trimmed is not None:
            payload['width'] = trimmed.width
            payload['height'] = trimmed.height
        return jsonify({'success': True, 'data': payload})
    except Exception as e:
        logger.error("drawing-wizard asset upload failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@login_required
def api_post_drawing_wizard_import_attachment(order_id):
    """실측 첨부를 마법사 에셋 폴더로 복사하고 참조 key를 반환한다(실측 원본 불변).

    실측 사진 키(``orders/<id>/...`` 접두)는 위저드 이미지 격리(``orders/<id>/drawing_wizard/``)
    규칙에 맞지 않으므로 인라인 참조가 불가능하다. 대신 요청 ``key`` 가 해당 주문의 실측
    첨부(``measurement``/``measure_photo``/``photo``)에 존재하는지 검증한 뒤, 원본 바이트를
    읽어 ``orders/<id>/drawing_wizard/assets/`` 로 새로 업로드한다(파일명 유지). OrderAttachment
    행은 만들지 않으며(위저드 에셋 관행), 실측 원본은 읽기만 하고 변경하지 않는다.
    """
    db = None
    try:
        db = get_db()
        order = _load_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        data = request.get_json(silent=True) or {}
        key = data.get('key')
        if not isinstance(key, str) or not key:
            return jsonify({'success': False, 'message': '실측 사진 키가 없습니다.'}), 400

        # 해당 주문의 실측 첨부(3종)에 존재하는 key만 허용(타 주문·비실측 category 차단).
        attachment = db.query(OrderAttachment).filter(
            OrderAttachment.order_id == order_id,
            OrderAttachment.storage_key == key,
            OrderAttachment.category.in_(list(_MEASURE_PHOTO_CATEGORIES)),
        ).first()
        if attachment is None:
            return jsonify({'success': False, 'message': '해당 주문의 실측 사진이 아닙니다.'}), 400

        storage = get_storage()
        raw = storage.read_file_bytes(key)
        if raw is None:
            return jsonify({'success': False, 'message': '실측 사진 원본을 찾을 수 없습니다.'}), 404

        filename = attachment.filename or (key.rsplit('/', 1)[-1] if key else 'measure.png')
        file_obj = FileStorage(stream=io.BytesIO(raw), filename=filename)
        result = storage.upload_file(file_obj, filename, f"orders/{order_id}/drawing_wizard/assets")
        if not result.get('success'):
            return jsonify({'success': False, 'message': '실측 사진 복사에 실패했습니다.'}), 500

        new_key = result.get('key')
        return jsonify({
            'success': True,
            'data': {
                'key': new_key,
                'view_url': f"/api/files/view/{new_key}",
                'filename': filename,
            },
        })
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("import-attachment rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard import-attachment failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@login_required
def api_post_drawing_wizard_sheet_png(order_id):
    """현재 시트 PNG를 '전달 대기'(``structured_data['drawing_wizard']['pending']``)로 보관한다.

    multipart ``file``(PNG) + form ``sheet_id`` + optional ``sheet_name``·``sig``(그림 지문). PNG는
    ``orders/<id>/drawing_wizard/exports/`` 로 업로드하고, sheet_id 별 pending 항목에
    ``{key, filename, at(KST), sheet_name}`` 을 기록한다. 저장/전달 분리 원칙에 따라
    OrderAttachment(주문 '도면' 탭)은 만들지 않으며(전달은 작업실 일괄 전송이 담당),
    같은 sheet_id 재저장 시 구 R2 파일을 삭제하고 덮어쓴다. ``updated_at`` 을 건드리지
    않으므로 PUT 낙관적 잠금과 충돌하지 않는다(별도 필드).
    """
    db = None
    try:
        db = get_db()
        order = _load_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        file = request.files.get('file')
        if not file or not file.filename:
            return jsonify({'success': False, 'message': '파일이 없습니다.'}), 400

        ext = os.path.splitext(file.filename)[1].lower()
        if ext != '.png':
            return jsonify({'success': False, 'message': 'PNG 파일만 저장할 수 있습니다.'}), 400

        # content_length는 신뢰 불가 → seek/tell로 실제 크기 확인.
        file.seek(0, 2)
        size = file.tell()
        file.seek(0)
        if size > _MAX_ASSET_BYTES:
            return jsonify({'success': False, 'message': '이미지 용량이 너무 큽니다(최대 10MB).'}), 400

        raw_sheet_id = request.form.get('sheet_id') or ''
        sheet_id = re.sub(r'[^A-Za-z0-9_-]', '', str(raw_sheet_id))[:40] or 'sheet'
        sheet_name = str(request.form.get('sheet_name') or sheet_id)[:_MAX_SHEET_NAME_LEN]
        sig = _clean_pending_sig(request.form.get('sig'))
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §3-3): 원래 시트 그림은 대기함에 넣지 않는다.
        blocked = sheet_png_block_reason(order, _load_structured_data(order), sheet_id)
        if blocked:
            return jsonify({'success': False, 'error': 'SHEET_LOCKED', 'message': blocked}), 409

        storage = get_storage()
        result = storage.upload_file(
            file, file.filename, f"orders/{order_id}/drawing_wizard/exports"
        )
        if not result.get('success'):
            return jsonify({'success': False, 'message': '파일 업로드에 실패했습니다.'}), 500
        key = result.get('key')

        # 업로드(느린 외부 호출)는 잠금 밖에서, 기록은 잠근 최신 행 위에서(2026-09-30 — 예전에는
        # 잠금 없이 읽은 옛 dict 를 되써서 그 사이 커밋된 전달·수정요청을 지웠다).
        order = _lock_active_order(db, order_id)
        if order is None or not _can_save_wizard(current_user, order):
            db.rollback()
            try:
                storage.delete_file(key)
            except Exception as del_err:
                logger.warning("sheet-png orphan upload delete failed (%s): %s", key, del_err)
            if order is None:
                return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        # 전달 대기함(pending)에 기록 — deepcopy(_load_structured_data) + flag_modified.
        sd = _load_structured_data(order)
        wiz = sd.get('drawing_wizard')
        if not isinstance(wiz, dict):
            wiz = {}
            sd['drawing_wizard'] = wiz
        pending = wiz.get('pending')
        if not isinstance(pending, dict):
            pending = {}
            wiz['pending'] = pending

        # 같은 시트 재저장 → 구 R2 파일 삭제 대상 확보(교체). 커밋 후 정리(삭제 실패는 로그만).
        old_entry = pending.get(sheet_id)
        old_key = old_entry.get('key') if isinstance(old_entry, dict) else None

        pending[sheet_id] = {
            'key': key,
            'filename': file.filename,
            'at': now_kst().strftime('%Y-%m-%d %H:%M'),
            'sheet_name': sheet_name,
        }
        if sig:
            pending[sheet_id]['sig'] = sig
        # 옛 대기 파일은 지금 어떤 도면 기록(전달된 현재본·이력·버전)도 안 쓸 때만 지운다(§10-14).
        stale = _deletable_after(db, order_id, sd, [old_key] if old_key and old_key != key else [])
        # 담당 미지정이면 저장한 도면팀 사용자를 담당으로 — 같은 잠금 쓰기(버전 +1 한 번)에 싣는다.
        auto_assigned = maybe_auto_assign_wizard_saver(db, order_id, sd, current_user)
        _write_structured(db, order_id, current_user.id, DRAWING_WIZARD_SHEET_PNG_POLICY_ID,
                          {'sheet_id': sheet_id, 'key': key}, sd)
        _audit_wizard(order, "DRAWING_WIZARD_SHEET_SAVED", note=sheet_name,
                      extra={"sheet_name": sheet_name, "storage_key": key})
        _audit_auto_assign(order, auto_assigned)
        db.commit()
        _invalidate_after_auto_assign(auto_assigned)

        for stale_key in stale:
            try:
                storage.delete_file(stale_key)
            except Exception as del_err:
                logger.warning("sheet-png pending stale delete failed (%s): %s", stale_key, del_err)

        return jsonify({'success': True, 'data': {'key': key, 'auto_assigned': auto_assigned}})
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("sheet-png rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard sheet-png failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@login_required
def api_get_drawing_wizard_asset_raw(order_id):
    """도면 마법사 에셋 원본 바이트를 same-origin으로 스트리밍한다(내보내기 canvas 오염 방지).

    운영(R2)에서 ``/api/files/view/<key>`` 는 presigned URL로 redirect되어 cross-origin이
    되므로 html2canvas 캡처 시 이미지가 누락된다. 본 엔드포인트는 앱이 바이트를 직접
    반환해 same-origin을 보장한다. key는 해당 주문의 drawing_wizard 접두사만 허용해
    경로 traversal·타 주문 참조를 차단한다. 열람 전용 사용자도 이미지를 봐야 하므로
    저장 권한(``_can_save_wizard``)은 요구하지 않는다(GET 조회와 동일 정책).
    """
    key = request.args.get('key') or ''
    if not key:
        return jsonify({'success': False, 'message': '이미지 참조 키가 없습니다.'}), 400
    if '..' in key or key.startswith('/'):
        return jsonify({'success': False, 'message': '비정상적인 경로입니다.'}), 400
    if not key.startswith(f'orders/{order_id}/drawing_wizard/'):
        return jsonify({'success': False, 'message': '이미지 참조 키 경로가 올바르지 않습니다.'}), 400

    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

    storage = get_storage()
    data = storage.read_file_bytes(key)
    if data is None:
        return jsonify({'success': False, 'message': '파일을 찾을 수 없습니다.'}), 404

    ext = os.path.splitext(key)[1].lower()
    mimetype = _ASSET_RAW_MIMETYPES.get(ext, 'application/octet-stream')
    response = Response(data, mimetype=mimetype)
    response.headers['Cache-Control'] = 'private, max-age=3600'
    return response
