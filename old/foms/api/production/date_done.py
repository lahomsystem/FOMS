"""날짜별 제작 완료 API(설계서 2026-12-17-split-date-production §9 · §13).

``POST /api/orders/<id>/production/date-done`` — 몸 ``{date: "YYYY-MM-DD", done: bool, idempotency_key?}``(멱등 열쇠는 머리글
``Idempotency-Key`` 도 받는다). 본문은 서비스 한 곳(:func:`foms.services.production.date_complete.finish_date` — 마지막 날이면
:mod:`foms.services.production.complete_order` 의 제작 완료 길 그대로). 이 모듈은 로그인 · 쓰기 문 · 몸 읽기 · 감사 함수 · 대시보드
캐시만 맡는다(공장마다 제작 완료 ``factory_done.py`` 와 같은 꼴).

* 문: 앞문 = 제작 완료와 같은 정책(매니페스트 두 곳 — ``PRODUCTION_EDIT`` · CSRF), 처리기 = 생산 쓰기 사람
  (:func:`~foms.services.production.write_access.can_write_production`) + 완료는 반장 · 관리자 · 검수 파트 계정, 완료 취소
  (``done: false``)는 반장 · 관리자(서비스 — 403 ``LEAD_REQUIRED``).
* 응답 ``{success, data: {date_done, stage, final, changed}, error}`` · 거절 ``{success: false, data: {code, …}, error: 글}``.
"""

from __future__ import annotations

import datetime
from typing import Any

from flask import Blueprint, g, jsonify, request

from db import get_db
# 감사는 지금 [제작 완료]와 같은 길(_audit_production → log_access) — 공장 완료 API 와 같은 이웃 모듈 읽기.
from foms.api.production.orders import _audit_production
from foms.api.production.lang_reply import register as _register_reply_lang
from foms.services.common.dashboard_cache import DASHBOARD_FAMILY_PRODUCTION, invalidate_order_dashboard_families
from foms.services.production.date_complete import finish_date
from foms.services.production.write_access import PRODUCTION_WRITE_DENIED_MESSAGE, can_write_production
from models import Order

erp_orders_date_done_bp = Blueprint("erp_orders_date_done", __name__, url_prefix="/api/orders")
# 영어 보기(2026-12-03 §4-3): 태블릿이 부르는 생산 API 라 안내 · 거절 글을 누른 계정 언어로(공장 완료 API 와 같은 고리).
_register_reply_lang(erp_orders_date_done_bp)


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _parse(body: dict[str, Any]) -> tuple[str, bool]:
    """몸 → (날, 완료 여부). 틀리면 ValueError."""
    day = str(body.get("date") or "").strip()
    done = body.get("done")
    try:
        datetime.date.fromisoformat(day)
    except ValueError:
        raise ValueError("날짜 값이 올바르지 않아요.") from None
    if len(day) != 10 or not isinstance(done, bool):
        raise ValueError("날짜 값이 올바르지 않아요.")
    return day, done


@erp_orders_date_done_bp.route("/<int:order_id>/production/date-done", methods=["POST"])
def api_production_date_done(order_id: int):
    """그 날 제품 제작 완료 · 완료 취소 — 남은 날이 그 날뿐이면 그 요청 안에서 시공 대기로 넘어간다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    if not can_write_production(user):
        return _fail(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
    body = request.get_json(silent=True) or {}
    try:
        day, done = _parse(body)
    except ValueError as exc:
        return _fail(400, "BAD_REQUEST", str(exc))
    idem = (str(body.get("idempotency_key") or "").strip() or (request.headers.get("Idempotency-Key") or "").strip())[:64]
    db = get_db()

    def _audit(order: Order, action: str, user_id: Any, note: Any = None, extra: Any = None) -> None:
        _audit_production(order, action, user_id, note=note, extra=extra)

    response = finish_date(db, order_id, user, body, idem or None, day=day, done=done, audit=_audit)
    payload, status = (response if isinstance(response, tuple) else (response, 200))
    if status == 200:
        order = db.get(Order, order_id)
        if order is not None:
            invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_PRODUCTION,))
    return payload, status
