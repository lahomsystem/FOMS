"""서버를 거쳐 첨부를 올리는 주소."""

from __future__ import annotations

import logging

from flask import Response, jsonify, request

from foms.areas.attachments.routes.common import signed_in_user, signed_in_user_id, undo_changes
from foms.areas.attachments.schemas.upload_request import UploadRefused
from foms.areas.attachments.service.shape import serialize_attachment
from foms.areas.attachments.service.upload import check_upload, upload_to_order
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.platform.db_lock_timeout import SAVE_FAILED_MESSAGE, is_lock_wait_timeout, lock_wait_timeout_payload
from foms.services.error_logging import log_handled_exception

logger = logging.getLogger("foms.api.files.order_routes")


def attached(order, attachment) -> Response:
    """새로 단 첨부를 화면에 돌려주는 답."""
    return jsonify({
        "success": True,
        "attachment": serialize_attachment(attachment, order=order, user=signed_in_user()),
    })


@login_required
def api_order_attachments_upload(order_id):
    """사진 · 영상 · 도면을 주문의 첨부로 올린다."""
    try:
        upload = check_upload(request.files, request.form, signed_in_user)
        order, attachment = upload_to_order(
            get_db(), order_id, upload, find_user=signed_in_user, actor_id=signed_in_user_id())
        return attached(order, attachment)
    except UploadRefused as refusal:
        return jsonify(refusal.body), refusal.status
    except Exception as e:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면이 읽는 꼴로 답한다
        undo_changes("order_routes rollback")
        if is_lock_wait_timeout(e):
            logger.warning("order attachment upload lock wait timeout (order_id=%s)", order_id, exc_info=True)
            return jsonify(lock_wait_timeout_payload()), 503
        log_handled_exception()
        # 올리는 화면은 error 칸이 있는 답만 그대로 보여 준다.
        return jsonify({"success": False, "error": SAVE_FAILED_MESSAGE, "message": SAVE_FAILED_MESSAGE}), 500


NEW_VIEWS = {"attachments.api_order_attachments_upload": api_order_attachments_upload}
