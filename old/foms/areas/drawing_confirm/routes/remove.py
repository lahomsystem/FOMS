"""고객이 확인하기 전에 도면 한 장을 빼는 주소."""

from __future__ import annotations

from flask import request
from flask.typing import ResponseReturnValue

from foms.areas.drawing_confirm.routes.order_write import (
    allowed_user,
    read_write_headers,
    refused,
    save_order_write,
    saved_answer,
)
from foms.areas.drawing_confirm.service.remove import read_remove_request, remove_drawing, remove_hashes, tell_removed
from foms.areas.drawing_confirm.service.remove_one import DRAWING_REMOVE_ONE_POLICY_ID
from foms.areas.drawing_confirm.service.revision import Refusal
from foms.core.db import get_db


def api_drawing_remove_one(order_id: int) -> ResponseReturnValue:
    """도면 한 장을 지금 도면 목록에서 빼 '뺀 도면'으로 옮긴다. 실패하면 아무것도 바꾸지 않는다."""
    user = allowed_user(DRAWING_REMOVE_ONE_POLICY_ID)
    if isinstance(user, Refusal):
        return refused(user)
    asked = read_remove_request(request.get_json(silent=True) or {})
    headers = read_write_headers(order_id, user, DRAWING_REMOVE_ONE_POLICY_ID)
    db = get_db()
    saved = save_order_write(
        db, headers, remove_hashes(order_id, asked), lambda session, order: remove_drawing(session, order, asked, user),
        failed="도면을 빼지 못했어요.")
    if isinstance(saved, Refusal):
        return refused(saved)
    tell_removed(db, order_id, saved)
    return saved_answer({"removed_key": asked.key, "filename": saved.filename if saved else None,
                         "remaining_keys": saved.remaining_keys if saved else []})
