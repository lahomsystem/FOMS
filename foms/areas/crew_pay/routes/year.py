"""한 해 시공비를 주는 주소."""

from __future__ import annotations

import logging
import re

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.crew_pay.routes.access import accounting_user, fail, ok
from foms.areas.crew_pay.service.year_view import year_view
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst

logger = logging.getLogger(__name__)
YEAR_RE = re.compile(r"^(19|20|21)\d{2}$")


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


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_pay_api.year": api_year,
}
