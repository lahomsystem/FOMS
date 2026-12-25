"""inspect_photos.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Callable, Optional

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service import inspect_photos as ip
from foms.areas.production_base.service.part_mark_write import (
    NOT_FOUND_MESSAGE,
    MarkRefusal,
    current_entry,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_marks.schemas.inspect_photos import (
    _BAD_REQUEST,
    _SAVE_FAILED,
)
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    ATTACHMENT_DASHBOARD_FAMILIES,
    invalidate_dashboard_families,
)
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.state_axes import read_main_stage
from models import Order


def _ok(data: dict[str, Any]):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _order_id(value: Any) -> int:
    text = str(value or "").strip()
    if not (text.isascii() and text.isdigit() and 0 < int(text) < 2**31):
        raise MarkRefusal(400, "BAD_REQUEST", _BAD_REQUEST)
    return int(text)


def _drawing_key(value: Any) -> str:
    text = str(value or "").strip()
    if not text or len(text) > 500:
        raise MarkRefusal(400, "BAD_REQUEST", _BAD_REQUEST)
    return text


def _run(work: Callable[[Any, Any], dict[str, Any]], *, write: bool, on_fail: Optional[Callable[[], None]] = None):
    """로그인 → 한 트랜잭션. 읽기는 되감고, 쓰기는 커밋한 뒤 화면 캐시를 비운다. 실패하면 되감고 올린 파일을 지운다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    db = get_db()
    done = False
    try:
        data = work(db, user)
        if write:
            db.commit()
        done = True
    except MarkRefusal as refusal:
        return _fail(refusal.status, refusal.code, refusal.message)
    except SQLAlchemyError:
        return _fail(500, "SAVE_FAILED", _SAVE_FAILED)
    finally:
        if not done or not write:
            db.rollback()
        if not done and on_fail is not None:
            on_fail()
    if write:
        invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
    return _ok(data)


def list_inspect_photos():
    """그 도면의 검수 사진과 이 사람이 올리고 지울 수 있는지."""

    def work(db: Any, user: Any) -> dict[str, Any]:
        order_id, key = _order_id(request.args.get("order_id")), _drawing_key(request.args.get("drawing_key"))
        order = (db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)).first())
        if order is None or not user_can_read_order(user, order):
            raise MarkRefusal(404, "NOT_FOUND", NOT_FOUND_MESSAGE)
        entry, sd = current_entry(order, key), order.structured_data or {}
        live = read_main_stage(order) == "PRODUCTION"
        rows = ip.rows_by_order(db, [order_id]).get(order_id, [])
        return {"photos": ip.views_by_key(sd, rows).get(key, []),
                "can_add": ip.can_add(user, sd, entry, order_marks(db, order_id), in_production=live),
                "can_delete": ip.can_remove(user, sd, key, sheet_factory(sd, entry), in_production=live)}

    return _run(work, write=False)
