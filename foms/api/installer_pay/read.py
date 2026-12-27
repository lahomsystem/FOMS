"""설치 시공비 — 달 화면 읽기(``GET /api/installer-pay/month?month=YYYY-MM[&worker=&day=&status=]``, 설계서 §5.3.2)와
확인 필요 모아 보기(``GET /api/installer-pay/issues?month=YYYY-MM``, §5.7.3).

카카오를 부르지 않고 행을 쓰지 않는다(거리는 기억 표에서 읽기만). 마감된 달이면 사본을 그대로 준다.
"""
from __future__ import annotations

import logging
import re

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.services.datetime_kst import get_today_kst
from foms.services.installer_pay.day_closing import attach_day_closes
from foms.services.installer_pay.line_tick_view import attach_ticks
from foms.services.installer_pay.month_view import STATUS_FILTERS, month_issues, month_view
from foms.services.installer_pay.settings import load_settings
from foms.services.installer_pay.worker_phones import attach_phones

logger = logging.getLogger(__name__)

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NAME_MAX = 40


@installer_pay_api_bp.route("/month", methods=["GET"], endpoint="month")
def api_month():
    """그 달 전부 — 숫자 칸 · 기사님 표 · 사람마다 줄 · 확인 필요 · 마감 상태."""
    actor, denied = accounting_user()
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
        attach_ticks(db, month, data.get("people"), settings, viewer_id=int(actor.id))   # 회계 체크 — 셈 · 지문 · 사본이 끝난 뒤에 붙여 돈에 닿지 않는다
        attach_day_closes(db, month, data, day, whole=worker is None and status == "all")
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 달 자료 읽기 실패 month=%s", month)
        return fail(500, "자료를 읽지 못했습니다. 잠시 뒤 다시 해 주세요.")
    db.rollback()
    return ok(data)


@installer_pay_api_bp.route("/issues", methods=["GET"], endpoint="issues")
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
