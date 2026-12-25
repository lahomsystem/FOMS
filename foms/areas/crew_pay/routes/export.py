"""엑셀로 내려받는 주소."""

from __future__ import annotations

import logging
from urllib.parse import quote

from flask import Response, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.crew_pay.routes.access import accounting_user, fail
from foms.areas.crew_pay.routes.read import MONTH_RE
from foms.areas.crew_pay.service.export import build_export, export_file_names
from foms.areas.crew_pay.service.month_view import month_view
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst

logger = logging.getLogger(__name__)
_NAME_MAX = 40
CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _disposition(month: str, worker: str | None) -> str:
    """한글 파일 이름은 RFC 5987(``filename*``), 옛 도구용 ASCII ``filename`` 도 같이."""
    korean, ascii_name = export_file_names(month, worker)
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(korean, safe='')}"


def api_export():
    """그 달 엑셀 — 사람마다 한 장. ``worker`` 가 있으면 그 기사님 한 장만."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    month = (request.args.get("month") or "").strip() or get_today_kst().strftime("%Y-%m")
    if not MONTH_RE.match(month):
        return fail(400, "달은 2026-11 처럼 연도-월로 적어 주세요.")
    worker = (request.args.get("worker") or "").strip()[:_NAME_MAX] or None
    db = get_db()
    try:
        view = month_view(db, month, worker=worker)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 엑셀 자료 읽기 실패 month=%s", month)
        return fail(500, "자료를 읽지 못했습니다. 잠시 뒤 다시 해 주세요.")
    db.rollback()
    if worker and not view.get("people"):
        return fail(404, "그 달에 그 기사님의 시공비가 없습니다.")
    response = Response(build_export(view), mimetype=CONTENT_TYPE)
    response.headers["Content-Disposition"] = _disposition(month, worker)
    response.headers["Cache-Control"] = "private, no-store"
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_pay_api.export": api_export,
}
