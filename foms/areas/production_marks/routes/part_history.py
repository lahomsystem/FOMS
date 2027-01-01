"""한 주문에서 도면 표시와 공정 칸이 바뀐 기록을 모두 주는 주소."""

from __future__ import annotations

from typing import Any

from flask import g, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service.part_constants import PRODUCTION_PART_KEYS
from foms.areas.production_marks.queries.part_history import (
    fetch_history_events,
    missing_names,
)
from foms.areas.production_marks.routes.answers import fail, ok, refuse_reader
from foms.areas.production_marks.service.part_history import history_item, matches
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


class _BadRequest(Exception):
    """주소에 실린 값이 틀렸다. 글은 화면에 그대로 나간다."""


def _parse_filters(args: Any) -> dict[str, Any]:
    """주소에 실린 값을 ``{order_id, part, key, sheet_id}`` 로 바꾼다. 틀리면 ``_BadRequest``."""
    raw = str(args.get("order_id") or "").strip()
    if not raw.isdigit() or int(raw) <= 0:
        raise _BadRequest("주문 번호가 올바르지 않아요.")
    part = str(args.get("part") or "").strip().lower() or None
    if part is not None and part not in PRODUCTION_PART_KEYS:
        raise _BadRequest("파트 값이 올바르지 않아요.")
    key = str(args.get("key") or "").strip() or None
    sheet_id = str(args.get("sheet_id") or "").strip() or None
    if (key and len(key) > 500) or (sheet_id and len(sheet_id) > 64):
        raise _BadRequest("도면 장이 올바르지 않아요.")
    return {"order_id": int(raw), "part": part, "key": key, "sheet_id": sheet_id}


def api_part_history():
    """한 주문의 바뀐 기록. 파트나 도면을 고르면 그것만 준다."""
    refused = refuse_reader(getattr(g, "current_user", None), "생산 화면을 볼 수 있는 직원만 볼 수 있어요.")
    if refused is not None:
        return refused
    try:
        filters = _parse_filters(request.args)
    except _BadRequest as exc:
        return fail(400, "BAD_REQUEST", str(exc))
    db = get_db()
    try:
        events, truncated = fetch_history_events(db, filters["order_id"])
        events = [e for e in events if matches(e, filters)]
        names = missing_names(db, events)
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("파트 기록")
        return fail(500, "READ_FAILED", "기록을 받아 오지 못했어요. 잠시 뒤 다시 해 주세요.")
    return ok({"order_id": filters["order_id"], "items": [history_item(e, names) for e in events],
               "truncated": truncated})


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"production_part_marks.api_part_history": api_part_history}
