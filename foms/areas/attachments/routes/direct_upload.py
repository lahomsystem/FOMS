"""저장소로 바로 올리는 길(올릴 자리 받기 · 다 올렸다고 알리기)의 주소."""

from __future__ import annotations

from flask import jsonify, request

from foms.areas.attachments.routes.common import refused, signed_in_user, signed_in_user_id, undo_changes
from foms.areas.attachments.routes.upload import attached
from foms.areas.attachments.schemas.upload_request import UploadRefused
from foms.areas.attachments.service.direct_upload import attach_uploaded_file, open_session, open_sessions
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.platform.db_lock_timeout import SAVE_FAILED_MESSAGE, is_lock_wait_timeout, lock_wait_timeout_payload
from foms.services.error_logging import log_handled_exception


@login_required
def api_upload_session():
    """파일 하나를 저장소로 바로 올릴 주소를 준다."""
    try:
        data = request.get_json(silent=True) or {}
        return jsonify({"success": True, **open_session(get_db(), signed_in_user, data)})
    except UploadRefused as refusal:
        return jsonify(refusal.body), refusal.status
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽는 꼴로 답한다
        log_handled_exception()
        return refused("파일을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


@login_required
def api_upload_session_batch():
    """파일 여럿을 저장소로 바로 올릴 주소를 준다. 올릴 수 없는 파일은 답에서 빠진다."""
    try:
        data = request.get_json(silent=True) or {}
        return jsonify({"success": True, "sessions": open_sessions(get_db(), signed_in_user, data)})
    except UploadRefused as refusal:
        return jsonify(refusal.body), refusal.status
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽는 꼴로 답한다
        log_handled_exception()
        return refused("파일을 올리지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


@login_required
def api_order_attachments_complete(order_id):
    """저장소에 다 올린 파일을 주문의 첨부로 적는다."""
    try:
        order, attachment = attach_uploaded_file(
            get_db(), order_id, request.get_json(silent=True) or {},
            find_user=signed_in_user, actor_id=signed_in_user_id(),
        )
        return attached(order, attachment)
    except UploadRefused as refusal:
        return jsonify(refusal.body), refusal.status
    except Exception as e:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면이 읽는 꼴로 답한다
        undo_changes("direct_upload rollback")
        if is_lock_wait_timeout(e):
            log_handled_exception("direct_upload lock wait timeout")
            return jsonify(lock_wait_timeout_payload()), 503
        log_handled_exception()
        return jsonify({"success": False, "error": SAVE_FAILED_MESSAGE, "message": SAVE_FAILED_MESSAGE}), 500


NEW_VIEWS = {
    "attachments.api_upload_session": api_upload_session,
    "attachments.api_upload_session_batch": api_upload_session_batch,
    "attachments.api_order_attachments_complete": api_order_attachments_complete,
}
