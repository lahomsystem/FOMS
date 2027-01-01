"""첨부를 지우고 되살리는 주소."""

from __future__ import annotations

from flask import jsonify

from foms.areas.attachments.routes.common import (
    find_attachment,
    find_order,
    refused,
    save_and_show,
    signed_in_user,
    signed_in_user_id,
    undo_changes,
)
from foms.areas.attachments.service.events import invalidate_attachment_caches
from foms.areas.attachments.service.permissions import can_delete_order_attachment
from foms.areas.attachments.service.remove import (
    delete_attachment,
    find_deleted_attachment,
    is_current_drawing,
    restore_attachment,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception

_DRAWING_IN_USE = {
    "success": False,
    "code": "DRAWING_IN_USE",
    "error": "DRAWING_IN_USE",
    "message": "지금 전달된 도면이라 첨부 탭에서 지울 수 없습니다. "
               "한 장만 빼려면 도면 카드의 [빼기]를 쓰세요. "
               "모두 거두려면 도면 작업실에서 전달을 취소해 주세요.",
}


@login_required
def api_order_attachments_delete(order_id, attachment_id):
    """첨부를 휴지통에 넣는다. 저장소 파일은 되살릴 수 있는 기간이 지난 뒤에 지운다."""
    try:
        db = get_db()
        attachment = find_attachment(db, order_id, attachment_id)
        if not attachment:
            return refused("첨부파일을 찾을 수 없습니다.", 404)
        order = find_order(db, order_id)
        if not can_delete_order_attachment(signed_in_user(), order, attachment):
            return refused(
                "첨부파일 삭제 권한이 없습니다. (관리자, 해당 주문 담당자, 업로드한 본인, 도면 칸은 도면팀만 가능)", 403)
        if is_current_drawing(order, attachment):
            return jsonify(_DRAWING_IN_USE), 409

        delete_attachment(db, order, attachment, actor_id=signed_in_user_id())
        db.commit()
        invalidate_attachment_caches()
        return jsonify({"success": True})
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면이 읽는 꼴로 답한다
        undo_changes("order_routes rollback")
        log_handled_exception()
        return refused("첨부 파일을 삭제하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


@login_required
def api_order_attachments_restore(order_id, attachment_id):
    """휴지통의 첨부를 되살린다. 저장소 파일이 이미 지워졌으면 거절한다."""
    try:
        db = get_db()
        attachment = find_deleted_attachment(db, order_id, attachment_id)
        if not attachment:
            return refused("삭제된 첨부파일을 찾을 수 없습니다.", 404)
        order = find_order(db, order_id)
        user = signed_in_user()
        if not can_delete_order_attachment(user, order, attachment):
            return refused(
                "첨부파일 복구 권한이 없습니다. (관리자, 해당 주문 담당자, 업로드한 본인, 도면 칸은 도면팀만 가능)", 403)

        file_gone = restore_attachment(db, attachment, actor_id=signed_in_user_id())
        if file_gone:
            return refused(file_gone, 409)
        return save_and_show(db, attachment, order, user)
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면이 읽는 꼴로 답한다
        undo_changes("order_routes rollback")
        log_handled_exception()
        return refused("첨부 파일을 복구하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


NEW_VIEWS = {
    "attachments.api_order_attachments_delete": api_order_attachments_delete,
    "attachments.api_order_attachments_restore": api_order_attachments_restore,
}
