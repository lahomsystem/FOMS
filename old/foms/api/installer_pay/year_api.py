"""설치 시공비 — 연 보기 읽기(``GET /api/installer-pay/year?year=YYYY``, 설계서 §5.3.2).

열두 달의 사람별 합계만 준다(확인 끝 · 마감 · 돈 드림 없음). 권한은 달 읽기와 같다(관리자 · 회계만).
카카오를 부르지 않고 행을 쓰지 않는다.
"""
from __future__ import annotations

import logging
import re

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.services.datetime_kst import get_today_kst
from foms.services.installer_pay.year_view import year_view

logger = logging.getLogger(__name__)

YEAR_RE = re.compile(r"^(19|20|21)\d{2}$")


@installer_pay_api_bp.route("/year", methods=["GET"], endpoint="year")
def api_year():
    """그해 열두 달 — 달마다 합계 · 사람마다 연 합계와 달마다 합계 · 연 숫자 칸."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    year = (request.args.get("year") or "").strip() or get_today_kst().strftime("%Y")
    if not YEAR_RE.match(year):
        return fail(400, "연도는 2026 처럼 네 자리로 적어 주세요.")
    db = get_db()
    try:
        data = year_view(db, int(year))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 연 자료 읽기 실패 year=%s", year)
        return fail(500, "자료를 읽지 못했습니다. 잠시 뒤 다시 해 주세요.")
    db.rollback()
    return ok(data)
