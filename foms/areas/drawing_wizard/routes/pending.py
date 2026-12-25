"""도면 마법사의 주소."""

import copy
import json

from flask import jsonify, request, session

from foms.api.drawing.wizard import logger
from foms.areas.drawing_as.service.drawing import is_as_drawing_stage
from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_handoff.service.transfer import perform_drawing_transfer
from foms.areas.drawing_handoff.service.transfer_plan import pending_send_mode
from foms.areas.drawing_wizard.queries.common import _load_order
from foms.areas.drawing_wizard.routes.common import _audit_wizard
from foms.areas.drawing_wizard.routes.state import _MSG_FORBIDDEN, _MSG_NOT_FOUND
from foms.areas.drawing_wizard.service.blank_sheet import NO_SHEET_TO_SEND_MESSAGE, blank_sheet_ids
from foms.areas.drawing_wizard.service.common import (
    _can_save_wizard,
    _load_structured_data,
    _lock_active_order,
    _write_structured,
)
from foms.areas.drawing_wizard.service.pending_delete import _enqueue_attachment_delete, _enqueue_pending_export_delete
from foms.areas.drawing_wizard.service.pending_versions import (
    _alive_pending_list,
    _current_sigs,
    _pending_list,
    _versions_prefix,
    delete_stale_version_files,
    stage_pending_snapshot,
    transfer_pending_as,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.revision import lock_order_row
from foms.services.storage import get_storage
from foms.web.auth import get_user_by_id
from models import OrderAttachment

DRAWING_WIZARD_PENDING_DELETE_POLICY_ID = 'DRAWING_WIZARD_PENDING_DELETE'


@login_required
def api_get_drawing_wizard_pending(order_id):
    """전달 대기 도면 목록 [{sheet_id, key, filename, at, sheet_name}] 을 반환한다(로그인 필요)."""
    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404
    sd = _load_structured_data(order)
    return jsonify({'success': True, 'data': {'pending': _pending_list(sd), 'current': _current_sigs(sd)}})


@login_required
def api_delete_drawing_wizard_pending(order_id: int, sheet_id: str):
    """전달 대기(pending) 저장 도면 1건을 삭제 예약한다(child DELETE_PENDING + STORAGE_DELETE outbox).

    ``sd['drawing_wizard']['pending'][sheet_id]`` JSON 엔트리를 제거하고, 그 export PNG
    (server-derived ``entry['key']``)를 ``drawing_wizard_pending`` child row 로 브리지해
    ``DELETE_PENDING`` 마크 + ``WIZARD_PENDING`` ``STORAGE_DELETE`` outbox 를 **한 tx** 로
    예약한다(실 R2 삭제·child ``DELETED`` 전이는 worker 의 공용 handler 소관 — **요청 tx 에서
    동기 외부 삭제는 하지 않는다**). 해당 시트에 도면 탭 첨부(``attachment_id``)가 연결돼
    있으면 그 ``OrderAttachment`` 행은 tx 에서 삭제하고 R2 blob 은 ``ORDER_EVENT``
    STORAGE_DELETE outbox 로 예약한다. **시트의 ``objects``(편집 중 캔버스)는 절대 건드리지
    않는다**(저장 도면만 취소·편집 상태 보존). ``structured_data`` 는 ``copy.deepcopy`` +
    ``flag_modified`` 로 갱신한다. object_key 는 client 를 신뢰하지 않고 서버 JSON·exports 접두
    검증에서만 유도한다.

    :param order_id: ERP 주문 id.
    :param sheet_id: 삭제할 pending 시트 식별자.
    :returns: Flask ``(response, status)`` 튜플. 성공 시
        ``{success, data:{sheet_id, deleted_key, pending_id}}``.
    """
    db = None
    try:
        db = get_db()
        # 첫 조회부터 행 잠금(2026-09-30) — 판정·deepcopy 는 잠근 최신 행 위에서.
        order = _lock_active_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        sd = copy.deepcopy(order.structured_data or {})
        dw = sd.get('drawing_wizard') if isinstance(sd, dict) else None
        pending = dw.get('pending') if isinstance(dw, dict) else None
        entry = pending.get(sheet_id) if isinstance(pending, dict) else None
        if not isinstance(entry, dict):
            return jsonify({'success': False, 'message': '삭제할 저장 도면이 없습니다.'}), 404

        owner_user_id = current_user.id if current_user else None

        # 1) export PNG → child DELETE_PENDING + WIZARD_PENDING STORAGE_DELETE outbox(한 tx).
        deleted_key, pending_id = _enqueue_pending_export_delete(
            db, order_id, entry, owner_user_id)

        # 2) 연결 도면탭 첨부 정리 — DB 행은 tx 에서 삭제, R2 blob 은 ORDER_EVENT outbox 로 예약.
        sheet = None
        for s in (dw.get('sheets') or []):
            if isinstance(s, dict) and s.get('id') == sheet_id:
                sheet = s
                break
        if isinstance(sheet, dict):
            attachment_id = sheet.get('attachment_id')
            if isinstance(attachment_id, int) and not isinstance(attachment_id, bool) and attachment_id > 0:
                att = db.query(OrderAttachment).filter(
                    OrderAttachment.id == attachment_id,
                    OrderAttachment.order_id == order_id,
                ).first()
                if att is not None:
                    _enqueue_attachment_delete(db, order_id, att, sheet, owner_user_id)

        # 3) pending JSON 엔트리 제거 — sheet.objects(편집 캔버스)는 보존한다.
        pending.pop(sheet_id, None)

        sd['drawing_wizard'] = dw
        _write_structured(db, order_id, current_user.id, DRAWING_WIZARD_PENDING_DELETE_POLICY_ID,
                          {'sheet_id': str(sheet_id)}, sd)
        _audit_wizard(order, "DRAWING_WIZARD_PENDING_DELETED", note=str(sheet_id),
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
            'message': f'오류 발생: {str(e)}',
        }), 500


@login_required
def api_post_drawing_wizard_transfer_pending(order_id):
    """전달 대기 도면을 담당자에게 전달한다(transfer-drawing 과 동일 효과 + 스냅샷 + pending 비움).

    body ``{note, mode}`` (mode in APPEND/REPLACE_ALL, 미지정이면 보낸 시트의 옛 판만 교체 — ``pending_send_mode``). pending 각 항목을
    ``files=[{key, filename}]`` 로 조립해 공용 전달 처리(``perform_drawing_transfer``)를
    호출한다(알림·drawing_current_files·status·히스토리 SSOT 재사용). 전달 성공 후 각 대기
    시트 상태를 버전 스냅샷으로 저장하고 pending 을 비운다. 응답 ``{success, data:{count, message}}``.
    """

    db = None
    try:
        db = get_db()
        # 첫 조회부터 행 잠금(2a-1②) — 활성 ERP 주문 판정(_load_order)은 잠근 최신 행 위에서.
        order = lock_order_row(db, order_id)
        if order is not None:
            order = _load_order(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

        current_user = get_user_by_id(session.get('user_id'))
        if not _can_save_wizard(current_user, order):
            return jsonify({'success': False, 'message': _MSG_FORBIDDEN}), 403

        data = request.get_json(silent=True) or {}
        note = data.get('note') or ''
        # 완료 주문 AS 도면(설계서 2026-11-11-as-drawing-after-completion §4.3): 시공이 끝난 주문에서
        # [저장] 창의 보내기는 AS 도면 보내기다 — 원래 최종 도면으로 가지 않는다(화면은 그대로).
        if is_as_drawing_stage(order):
            return transfer_pending_as(db, order, current_user, note)
        mode = (data.get('mode') or '').upper()
        if mode not in ('APPEND', 'REPLACE_ALL'):
            mode = ''

        sd_now = _load_structured_data(order)
        mode = pending_send_mode(mode, effective_drawing_status(sd_now, default='PENDING'))
        pending_items = _alive_pending_list(sd_now)
        if not pending_items:
            return jsonify({'success': False, 'message': '전달할 대기 도면이 없습니다.'}), 400
        # 그림 없는 빈 시트는 서버가 한 번 더 뺀다(설계서 2026-12-16-blank-drawing-sheets). 시트를 못 찾으면 빼지 않는다.
        blank = blank_sheet_ids(sd_now, [p['sheet_id'] for p in pending_items])
        if blank:
            pending_items = [p for p in pending_items if p['sheet_id'] not in blank]
            if not pending_items:
                db.rollback()   # 처음 조회에서 잡은 행 잠금을 푼다
                return jsonify({'success': False, 'message': NO_SHEET_TO_SEND_MESSAGE}), 400

        files = [{'key': p['key'], 'filename': p['filename'], 'sheet_id': p['sheet_id'], 'sig': p.get('sig') or ''}
                 for p in pending_items]
        # 빈 시트를 뺐으면 보낸 시트만 스냅샷 · 대기함에서 뺀다(빈 시트의 대기 그림은 그대로 남는다). 안 뺐으면 예전처럼 전부.
        snapshot_ids = [p['sheet_id'] for p in pending_items] if blank else None
        # 대기 시트 전체의 버전 스냅샷 + pending 비움을 전달 쓰기에 실어 한 트랜잭션으로(리뷰 P2).
        stale_keys: list = []
        payload, status = perform_drawing_transfer(
            db, order, order_id, current_user, session.get('user_id'),
            note=note, mode=mode, files=files,
            prepare_structured=lambda sd: stage_pending_snapshot(
                sd, order_id, current_user, sheet_ids=snapshot_ids, stale_keys=stale_keys),
            # 생산·시공 단계 보내기 전 확인(설계서 2026-11-25 §2-3) — 물어본 도면 열쇠 목록 · 시공 대기 표지
            ack_worked=data.get('ack_worked'), ack_order_made=bool(data.get('ack_order_made')),
            sheet_factories=data.get('sheet_factories'),   # 바로 반영 창에서 함께 고른 공장(사장님 12-22)
        )
        if not payload.get('success'):
            return jsonify(payload), status
        delete_stale_version_files(stale_keys)  # 커밋 뒤에만

        count = len(files)
        return jsonify({
            'success': True,
            'data': {'count': count, 'message': payload.get('message') or f'{count}장 전달됨',
                     'changed': payload.get('changed')},
        })
    except Exception as e:
        if db is not None:
            try:
                db.rollback()
            except Exception as rb_err:
                logger.warning("transfer-pending rollback failed: %s", rb_err, exc_info=True)
        logger.error("drawing-wizard transfer-pending failed: %s", e, exc_info=True)
        return jsonify({'success': False, 'message': f'오류 발생: {str(e)}'}), 500


@login_required
def api_get_drawing_wizard_versions(order_id):
    """저장된 버전 스냅샷 포인터 목록을 반환한다(로그인 필요, 열람 전용도 조회 가능)."""
    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404
    sd = _load_structured_data(order)
    dw = sd.get('drawing_wizard')
    versions = dw.get('versions') if isinstance(dw, dict) else None
    if not isinstance(versions, list):
        versions = []
    return jsonify({'success': True, 'data': {'versions': versions}})


@login_required
def api_get_drawing_wizard_version_content(order_id):
    """버전 스냅샷 파일(시트 1장 JSON)의 내용을 반환한다(접두사·경로 격리 검증).

    ``key`` 는 해당 주문의 버전 접두사(``orders/<id>/drawing_wizard/versions/``)만 허용해
    경로 traversal·타 주문 참조를 차단한다. 저장 권한은 요구하지 않는다(GET 조회 정책).
    """
    key = request.args.get('key') or ''
    if not key:
        return jsonify({'success': False, 'message': '버전 키가 없습니다.'}), 400
    if '..' in key or key.startswith('/'):
        return jsonify({'success': False, 'message': '비정상적인 경로입니다.'}), 400
    if not key.startswith(_versions_prefix(order_id)):
        return jsonify({'success': False, 'message': '버전 키 경로가 올바르지 않습니다.'}), 400

    db = get_db()
    order = _load_order(db, order_id)
    if not order:
        return jsonify({'success': False, 'message': _MSG_NOT_FOUND}), 404

    storage = get_storage()
    raw = storage.read_file_bytes(key)
    if raw is None:
        return jsonify({'success': False, 'message': '버전 파일을 찾을 수 없습니다.'}), 404
    try:
        sheet = json.loads(raw.decode('utf-8'))
    except (ValueError, TypeError, UnicodeDecodeError):
        return jsonify({'success': False, 'message': '버전 파일을 해석할 수 없습니다.'}), 500
    return jsonify({'success': True, 'data': {'sheet': sheet}})
