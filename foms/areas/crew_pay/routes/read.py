"""한 달 시공비와 확인 필요 목록을 주는 주소."""

from __future__ import annotations

import logging
import re

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.crew_pay.routes.access import accounting_user, fail, ok
from foms.areas.crew_pay.service.line_tick_view import attach_ticks
from foms.areas.crew_pay.service.month_extras import STATUS_FILTERS
from foms.areas.crew_pay.service.month_view import month_issues, month_view
from foms.areas.crew_pay.service.settings import load_settings
from foms.areas.crew_pay.service.worker_phones import attach_phones
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst

logger = logging.getLogger(__name__)
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NAME_MAX = 40


def api_month():
    """그 달 전부 — 숫자 칸 · 기사님 표 · 사람마다 줄 · 확인 필요 · 마감 상태."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    month = (request.args.get("month") or "").strip() or get_today_kst().strftime("%Y-%m")
    if not MONTH_RE.match(month):
        return fail(400, "달은 2026-11 처럼 연도-월로 적어 주세요.")
    worker = (request.args.get("worker") or "").strip()[:_NAME_MAX] or None
    day = (request.args.get("day") or "").strip() or None
    if day is not None and (not _DAY_RE.match(day) or day[:7] != month):
        return fail(400, "날은 그 달 안의 2026-11-05 처럼 적어 주세요.")
    status = (request.args.get("status") or "").strip() or "all"
    if status not in STATUS_FILTERS:
        return fail(400, "시공 끝 거르기는 all · done · notdone 가운데 하나로 적어 주세요.")
    db = get_db()
    try:
        data = month_view(db, month, worker=worker, day=day, status=status)
        settings = load_settings(db)[1]
        attach_phones(db, data.get("people"), settings)   # 회계 화면의 [기사님께 전화] — 폰 쪽 자료에는 넣지 않는다
        attach_ticks(db, month, data.get("people"), settings)   # 회계 체크 — 셈 · 지문 · 사본이 끝난 뒤에 붙여 돈에 닿지 않는다
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 달 자료 읽기 실패 month=%s", month)
        return fail(500, "자료를 읽지 못했습니다. 잠시 뒤 다시 해 주세요.")
    db.rollback()
    return ok(data)


def api_issues():
    """그 달 확인 필요를 종류마다 — 몇 건인지 · 합계에서 무엇이 빠지는지 · 어떻게 푸는지 · 한 건 한 건."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    month = (request.args.get("month") or "").strip() or get_today_kst().strftime("%Y-%m")
    if not MONTH_RE.match(month):
        return fail(400, "달은 2026-11 처럼 연도-월로 적어 주세요.")
    db = get_db()
    try:
        data = month_issues(db, month)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 확인 필요 읽기 실패 month=%s", month)
        return fail(500, "자료를 읽지 못했습니다. 잠시 뒤 다시 해 주세요.")
    db.rollback()
    return ok(data)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_pay_api.month": api_month,
    "installer_pay_api.issues": api_issues,
}
