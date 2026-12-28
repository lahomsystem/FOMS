"""설치 시공비 — 엑셀 내려받기(``GET /api/installer-pay/export?month=YYYY-MM[&worker=이름]``, 설계서 §5.3.2).

권한 · 달 자료 읽기는 달 화면(:mod:`.read`)과 같다 — 관리자 · 회계만, 마감된 달이면 사본을 그대로 쓴다.
읽기만 하므로 쓰기 가드 목록에는 오르지 않는다. 기사님마다 장 한 장(``worker`` 를 주면 그 한 분만).
"""
from __future__ import annotations

import logging
from urllib.parse import quote

from flask import Response, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp
from foms.api.installer_pay.read import MONTH_RE
from foms.services.datetime_kst import get_today_kst
from foms.services.installer_pay.export import build_export, export_file_names
from foms.services.installer_pay.month_view import month_view

logger = logging.getLogger(__name__)

_NAME_MAX = 40
CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _disposition(month: str, worker: str | None) -> str:
    """한글 파일 이름은 RFC 5987(``filename*``), 옛 도구용 ASCII ``filename`` 도 같이."""
    korean, ascii_name = export_file_names(month, worker)
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(korean, safe='')}"


@installer_pay_api_bp.route("/export", methods=["GET"], endpoint="export")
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
