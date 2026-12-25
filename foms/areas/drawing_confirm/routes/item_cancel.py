"""도면을 확정한 뒤 제품 하나를 취소하는 주소."""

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
from foms.areas.drawing_confirm.service.item_cancel import (
    cancel_hashes,
    cancel_item,
    read_cancel_request,
    tell_cancel,
)
from foms.areas.drawing_confirm.service.revision import Refusal
from foms.core.db import get_db

#: 할 수 있는 사람을 정한 규칙의 이름. 도면 작업실이 단추를 보일 때도 같은 규칙을 본다.
ITEM_CANCEL_POLICY_ID = "ITEM_CANCEL"


def api_order_item_cancel_after_confirm(order_id: int, uid: str) -> ResponseReturnValue:
    """도면을 확정한 뒤 제품 하나를 취소한다. 실패하면 아무것도 바꾸지 않는다."""
    user = allowed_user(ITEM_CANCEL_POLICY_ID)
    if isinstance(user, Refusal):
        return refused(user)
    asked = read_cancel_request(request.get_json(silent=True) or {}, uid)
    headers = read_write_headers(order_id, user, ITEM_CANCEL_POLICY_ID)
    db = get_db()
    saved = save_order_write(
        db, headers, cancel_hashes(order_id, asked), lambda session, order: cancel_item(session, order, asked, user),
        failed="제품을 취소하지 못했어요.")
    if isinstance(saved, Refusal):
        return refused(saved)
    tell_cancel(db, order_id, saved)
    return saved_answer(saved.summary if saved else {})
