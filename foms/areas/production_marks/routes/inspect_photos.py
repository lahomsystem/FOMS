"""도면의 검수 사진을 보고 올리고 지우는 주소."""

from __future__ import annotations

from typing import Any, Callable, Optional

from flask import g, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service import inspect_photos as ip
from foms.areas.production_base.service.part_mark_write import (
    NOT_FOUND_MESSAGE,
    MarkRefusal,
    current_entry,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_marks.queries.inspect_photo_write import (
    add_photo,
    discard_uploads,
)
from foms.areas.production_marks.routes.answers import fail, login_needed, ok
from foms.areas.production_marks.schemas.inspect_photo_write import PhotoJob
from foms.areas.production_marks.service.inspect_photo_write import delete_photo
from foms.core.db import get_db
from foms.core.cache import ATTACHMENT_DASHBOARD_FAMILIES, invalidate_dashboard_families
from foms.services.error_logging import log_handled_exception
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.state_axes import read_main_stage
from models import Order

_BAD_REQUEST = "보낸 값이 올바르지 않아요."
_SAVE_FAILED = "저장하지 못했어요. 잠시 뒤 다시 눌러 주세요."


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
    """로그인을 보고 일을 한 번에 저장한다. 읽기는 되돌리고, 쓰기는 저장한 뒤 화면 캐시를 비운다. 실패하면 ``on_fail`` 을 부른다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return login_needed()
    db = get_db()
    done = False
    try:
        data = work(db, user)
        if write:
            db.commit()
        done = True
    except MarkRefusal as refusal:
        return fail(refusal.status, refusal.code, refusal.message)
    except SQLAlchemyError:
        log_handled_exception("검수 사진")
        return fail(500, "SAVE_FAILED", _SAVE_FAILED)
    finally:
        if not done or not write:
            db.rollback()
        if not done and on_fail is not None:
            on_fail()
    if write:
        invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)
    return ok(data)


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


def add_inspect_photo():
    """사진 한 장을 올린다. 머리글 ``Idempotency-Key`` 가 같은 요청이 여러 번 와도 한 장만 남는다."""
    jobs: list[PhotoJob] = []

    def work(db: Any, user: Any) -> dict[str, Any]:
        file = request.files.get("file")
        if file is None or not file.filename:
            raise MarkRefusal(400, "BAD_REQUEST", _BAD_REQUEST)
        jobs.append(PhotoJob(_order_id(request.form.get("order_id")), _drawing_key(request.form.get("drawing_key")), file,
                             (request.headers.get("Idempotency-Key") or "").strip()[:64]))
        return add_photo(db, user, jobs[0])

    return _run(work, write=True, on_fail=lambda: discard_uploads(jobs[0]) if jobs else None)


def delete_inspect_photo(photo_id: int):
    """사진 한 장을 지운다. 제작을 마친 뒤에는 관리자만 지울 수 있다."""
    return _run(lambda db, user: delete_photo(db, user, photo_id), write=True)


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "production_inspect_photos.list_inspect_photos": list_inspect_photos,
    "production_inspect_photos.add_inspect_photo": add_inspect_photo,
    "production_inspect_photos.delete_inspect_photo": delete_inspect_photo,
}
