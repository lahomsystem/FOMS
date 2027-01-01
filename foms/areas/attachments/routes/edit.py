"""첨부의 품목 · AS 종류 · 차례를 고치는 주소."""

from __future__ import annotations

from flask import jsonify, request

from foms.areas.attachments.routes.common import (
    find_attachment,
    find_order,
    refused,
    save_and_show,
    signed_in_user,
    signed_in_user_id,
    undo_changes,
)
from foms.areas.attachments.schemas.categories import parse_attachment_item_index
from foms.areas.attachments.service.edit import AttachmentChange, apply_change, as_group, change_refusal, save_order
from foms.areas.attachments.service.events import invalidate_attachment_caches
from foms.areas.attachments.service.permissions import user_may_reorder_attachments
from foms.areas.attachments.service.shape import serialize_attachment
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


def _parse_patch_as_kind(raw) -> tuple:
    """AS 종류를 읽는다. 'drawing' 은 도면, null · '' · 'photo' 는 사진(None), 그 밖은 오류.

    Returns:
        ``(ok, 값|None, 오류문구|None)``.
    """
    if raw is None:
        return True, None, None
    text = str(raw).strip().lower() if isinstance(raw, str) else None
    if text == "drawing":
        return True, "drawing", None
    if text in ("", "photo"):
        return True, None, None
    return False, None, "as_kind 는 'drawing' 또는 null(사진) 이어야 합니다."


def _read_change(payload: dict) -> tuple[AttachmentChange | None, str | None]:
    """고칠 것을 읽는다. ``(고칠 것, 오류 문구)`` 가운데 하나만 채운다."""
    has_kind = "as_kind" in payload
    has_item = "item_index" in payload
    if not has_item and not has_kind:
        return None, "item_index 필드가 필요합니다."
    item_index = as_kind = None
    if has_item:
        ok, item_index, error = parse_attachment_item_index(payload.get("item_index"))
        if not ok:
            return None, error
    if has_kind:
        ok, as_kind, error = _parse_patch_as_kind(payload.get("as_kind"))
        if not ok:
            return None, error
    return AttachmentChange(has_item=has_item, item_index=item_index, has_kind=has_kind, as_kind=as_kind), None


@login_required
def api_order_attachments_patch(order_id, attachment_id):
    """첨부를 어느 품목에 이을지, AS 첨부가 사진인지 도면인지 고친다."""
    try:
        change, error = _read_change(request.get_json(silent=True) or {})
        if change is None:
            return refused(error, 400)

        db = get_db()
        attachment = find_attachment(db, order_id, attachment_id)
        if not attachment:
            return refused("첨부파일을 찾을 수 없습니다.", 404)
        order = find_order(db, order_id)
        user = signed_in_user()
        refusal = change_refusal(user, order, attachment, change)
        if refusal:
            return refused(*refusal)

        apply_change(db, attachment, change, actor_id=signed_in_user_id())
        return save_and_show(db, attachment, order, user)
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면이 읽는 꼴로 답한다
        undo_changes("order_routes rollback")
        log_handled_exception()
        return refused("첨부 파일 정보를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


def _parse_reorder_as_log_id(payload: dict) -> tuple:
    """차례를 바꿀 AS 기록의 번호. 빠지면 오류이고, null 은 어느 기록에도 안 달린 첨부를 뜻한다.

    Returns:
        ``(ok, group_id|None, 오류문구|None)``.
    """
    if not isinstance(payload, dict) or "as_log_id" not in payload:
        return False, None, "as_log_id 필드가 필요합니다."
    raw = payload.get("as_log_id")
    if raw is None:
        return True, None, None
    if not isinstance(raw, str) or not raw.strip():
        return False, None, "as_log_id 가 올바르지 않습니다."
    group_id = raw.strip()
    if len(group_id) > 64:
        return False, None, "as_log_id 가 올바르지 않습니다."
    return True, group_id, None


def _parse_reorder_ids(raw) -> tuple:
    """새 차례대로 적은 첨부 번호들. 같은 번호가 두 번 있으면 오류.

    Returns:
        ``(ids|None, 오류문구|None)``.
    """
    if not isinstance(raw, list):
        return None, "ids 는 배열이어야 합니다."
    ids: list[int] = []
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int):
            return None, "ids 는 첨부 id(정수) 배열이어야 합니다."
        if item in ids:
            return None, "ids 에 중복이 있습니다."
        ids.append(item)
    return ids, None


def _read_order(payload: dict) -> tuple[str | None, list[int], str | None]:
    """바꿀 차례를 읽는다. ``(AS 기록 번호, 첨부 번호들, 오류 문구)``."""
    ok, group_id, error = _parse_reorder_as_log_id(payload)
    if not ok:
        return None, [], error
    ids, error = _parse_reorder_ids(payload.get("ids"))
    return group_id, ids or [], error


@login_required
def api_order_attachments_reorder(order_id):
    """한 AS 기록에 달린 첨부의 차례를 저장한다.

    ``ids`` 에는 그 기록의 첨부가 빠짐없이 들어 있어야 한다. 차례를 바꿀 수 있는 사람이 아니면
    첨부마다 고칠 수 있어야 하고, 하나라도 안 되면 아무것도 저장하지 않는다.
    """
    try:
        group_id, ids, error = _read_order(request.get_json(silent=True) or {})
        if error:
            return refused(error, 400)

        db = get_db()
        order = find_order(db, order_id)
        if not order:
            return refused("주문을 찾을 수 없습니다.", 404)
        live = as_group(db, order_id, group_id)
        live_by_id = {attachment.id: attachment for attachment in live}
        if set(ids) != set(live_by_id):
            return refused("이 기록의 첨부 목록과 일치하지 않습니다.", 400)
        user = signed_in_user()
        if not user_may_reorder_attachments(user, order, live):
            return refused("첨부파일 순서 변경 권한이 없습니다.", 403)

        ordered = [live_by_id[attachment_id] for attachment_id in ids]
        save_order(db, ordered, group_id, actor_id=signed_in_user_id())
        db.commit()
        invalidate_attachment_caches()
        return jsonify({
            "success": True,
            "attachments": [serialize_attachment(attachment, order=order, user=user) for attachment in ordered],
        })
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고 화면이 읽는 꼴로 답한다
        undo_changes("order_routes reorder rollback")
        log_handled_exception()
        return refused("첨부 파일 순서를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)


NEW_VIEWS = {
    "attachments.api_order_attachments_patch": api_order_attachments_patch,
    "attachments.api_order_attachments_reorder": api_order_attachments_reorder,
}
