"""쓰다 만 주문을 저절로 저장하고, 거기에 붙일 파일을 올린다."""

from __future__ import annotations

import os
from typing import Any

from foms.areas.order_new.service.draft_attachments import (
    draft_attachment_folder,
    validate_draft_attachment_upload,
)
from foms.areas.order_new.service.drafts import (
    OrderDraftConflictError,
    OrderDraftNotFoundError,
    OrderDraftUnchanged,
    format_updated_at,
    upsert_draft,
    validate_draft_payload,
)
from foms.core.db import get_db
from foms.core.files import file_view_url, get_storage
from foms.services.error_logging import words_for_screen

#: 답 본문과 상태 번호.
Answer = tuple[dict[str, Any], int]

_NOT_SAVED = "임시 저장을 하지 못했습니다. 잠시 뒤 다시 해 주세요."


def save_draft(user_id: int, draft_key: str, body: dict[str, Any], *, if_match: str | None, late: bool) -> Answer:
    """초안을 저장한다. ``if_match`` 가 저장된 판과 다르면 덮어쓰지 않고 409 를 준다."""
    try:
        step = int(body.get("step") or 1)
        payload = validate_draft_payload(body.get("payload") or body)
    except (TypeError, ValueError) as exc:
        return {"success": False, "error": words_for_screen(exc, _NOT_SAVED, "order-draft")}, 400
    order_id = body.get("order_id")
    order_id_int = int(order_id) if order_id is not None and str(order_id).isdigit() else None

    db = get_db()
    try:
        row = upsert_draft(
            db,
            user_id=user_id,
            draft_key=draft_key,
            step=step,
            payload=payload,
            if_match=if_match,
            order_id=order_id_int,
            late=late,
        )
        db.commit()
    except (OrderDraftUnchanged, OrderDraftNotFoundError, OrderDraftConflictError, ValueError) as exc:
        db.rollback()
        return _not_saved(exc)
    if row is None:
        # 값이 하나도 없는 새 초안이라 줄을 만들지 않았다. 실패가 아니므로 화면은 오프라인 큐에
        # 넣지 않고, 4단계 발송의 강제 저장도 성공으로 받는다.
        return {"success": True, "saved": False, "updated_at": "", "step": step}, 200
    return {
        "success": True, "saved": True, "updated_at": format_updated_at(row.updated_at), "step": row.step,
    }, 200


def _not_saved(exc: Exception) -> Answer:
    """초안을 고쳐 쓰지 않은 까닭을 답으로 바꾼다. 바뀐 것이 없을 때는 성공이다."""
    if isinstance(exc, OrderDraftUnchanged):
        same = {key: exc.current[key] for key in ("updated_at", "step")}
        return {"success": True, "saved": True, "unchanged": True, **same}, 200
    if isinstance(exc, OrderDraftNotFoundError):
        return {"success": False, "error": "DRAFT_GONE"}, 410
    if isinstance(exc, OrderDraftConflictError):
        return {"success": False, "error": "CONFLICT", "current": exc.current}, 409
    return {"success": False, "error": words_for_screen(exc, _NOT_SAVED, "order-draft")}, 400


def upload_draft_attachment(user_id: int, draft_key: str, file: Any) -> Answer:
    """올린 파일을 초안 폴더에 두고, 초안에 적어 둘 ``tmp_key`` 를 돌려준다."""
    if not file or not file.filename:
        return {"success": False, "error": "NO_FILE"}, 400
    err = validate_draft_attachment_upload(file.filename, _size_of(file))
    if err:
        return {"success": False, "error": err}, 400

    result = get_storage().upload_file(file, file.filename, draft_attachment_folder(user_id, draft_key))
    if not result.get("success"):
        return {"success": False, "error": result.get("message") or "UPLOAD_FAILED"}, 500
    tmp_key = str(result.get("key") or "").strip()
    if not tmp_key:
        return {"success": False, "error": "UPLOAD_FAILED"}, 500
    return {
        "success": True,
        "data": {"tmp_key": tmp_key, "filename": file.filename, "view_url": file_view_url(tmp_key)},
    }, 200


def _size_of(file: Any) -> int:
    """파일 크기를 재고 읽는 자리를 처음으로 되돌린다."""
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(0)
    return size
