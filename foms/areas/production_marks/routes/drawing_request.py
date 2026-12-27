"""공장이 도면을 고쳐 달라고 하는 주소. 요청 보내기와 요청에 붙일 사진 올리기."""

from __future__ import annotations

import logging
from typing import Any

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_marks.routes.answers import fail
from foms.areas.production_marks.service.drawing_request_write import (
    RequestJob,
    drop_copied_pen,
    is_open_order,
    request_answer,
    save_request_photo,
    tell_drawing_team,
    write_request,
)
from foms.core.db import get_db
from foms.core.order_doc import RevisionError, read_doc
from foms.services.orders.drawing_fix_marks import FixRefusal
from foms.services.orders.drawing_fix_requests import (
    INVALID_STAGE,
    MESSAGES,
    PHOTOS_BAD,
    REQUEST_FORBIDDEN,
    REQUEST_PHOTOS,
    STAGE_PRODUCTION,
    RequestRefusal,
    can_request_people,
    has_requestable_drawing,
)
from foms.services.orders.state_axes import read_main_stage
from models import Order

logger = logging.getLogger(__name__)

_SAVE_FAILED = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."
_NOT_FOUND = "주문을 찾을 수 없어요."


def _refuse_sender(user: Any):
    """도면 수정을 요청할 수 없는 사람에게 줄 거절 답. 할 수 있으면 None."""
    if user is None:
        return fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    if not can_request_people(user):
        return fail(403, REQUEST_FORBIDDEN, MESSAGES[REQUEST_FORBIDDEN])
    return None


def _failed(order_id: int, exc: Exception):
    """저장하지 못한 까닭마다 줄 답."""
    if isinstance(exc, (RequestRefusal, FixRefusal)):
        return fail(exc.status, exc.code, exc.message)
    if isinstance(exc, LookupError):
        return fail(404, "NOT_FOUND", _NOT_FOUND)
    if isinstance(exc, RevisionError):
        return fail(exc.status_code, exc.error_code, _SAVE_FAILED)
    logger.error("[DRAWING_REQUEST] order %s: %s", order_id, exc, exc_info=exc)
    return fail(500, "SAVE_FAILED", _SAVE_FAILED)


def api_production_drawing_request(order_id: int):
    """도면 수정 요청. 고른 도면이 그 자리에서 막히고 도면팀에 알림이 간다."""
    user = getattr(g, "current_user", None)
    refused = _refuse_sender(user)
    if refused is not None:
        return refused
    idem = (request.headers.get("Idempotency-Key") or "").strip()[:64] or None
    job = RequestJob(order_id=order_id, user=user, body=request.get_json(silent=True), idem=idem)
    db = get_db()
    try:
        result = write_request(db, job)
        db.commit()
        floor_alarm.flush(db)
    except (RequestRefusal, FixRefusal, LookupError, RevisionError, SQLAlchemyError) as exc:
        db.rollback()
        drop_copied_pen(job)
        return _failed(order_id, exc)
    tell_drawing_team(db, user, result)
    return jsonify({"success": True, "data": request_answer(result), "error": None})


def _refuse_photo_order(user: Any, order: Any):
    """사진을 받을 수 없는 주문에 줄 거절 답. 받을 수 있으면 None."""
    if not is_open_order(order):
        return fail(404, "NOT_FOUND", _NOT_FOUND)
    if read_main_stage(order) != STAGE_PRODUCTION:
        return fail(409, INVALID_STAGE, MESSAGES[INVALID_STAGE])
    if not has_requestable_drawing(user, read_doc(order.structured_data)):  # 남의 공장 주문
        return fail(403, REQUEST_FORBIDDEN, MESSAGES[REQUEST_FORBIDDEN])
    return None


def api_production_drawing_request_photo(order_id: int):
    """요청을 보내기 전에 사진 한 장을 올린다. 답은 ``{file: {key, filename, view_url}}``."""
    user = getattr(g, "current_user", None)
    refused = _refuse_sender(user)
    if refused is not None:
        return refused
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        return fail(400, REQUEST_PHOTOS, PHOTOS_BAD)
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id).first()
    refused = _refuse_photo_order(user, order)
    if refused is not None:
        return refused
    file = save_request_photo(db, order, user, upload)
    if file is None:
        return fail(400, REQUEST_PHOTOS, PHOTOS_BAD)
    return jsonify({"success": True, "data": {"file": file}, "error": None})


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_drawing_request.api_production_drawing_request": api_production_drawing_request,
    "erp_orders_drawing_request.api_production_drawing_request_photo": api_production_drawing_request_photo,
}
