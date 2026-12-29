"""기사님 휴무 신청 JSON API(설계서 ``docs/specs/2026-12-17-installer-dayoff-and-notices_SPEC.md`` §1).

Blueprint ``installer_dayoff_bp``:

- ``GET  /api/construction/dayoff`` — 내 휴무 화면 자료(이름 · 오늘 · 신청 첫날 · 쉬는 날 · 달마다 횟수 · 내 신청 · 일 잡힌 날).
- ``POST /api/construction/dayoff`` — ``{dates: ["YYYY-MM-DD", ...], memo}`` 신청.
- ``POST /api/construction/dayoff/<id>/cancel`` — 본인 신청 취소(받은 휴무면 출고 설정 휴무일에서도 뺀다).

쓰기는 공용 CSRF · Origin 가드와 정책 ``CONSTRUCTION_EDIT`` 뒤에 있고, 처리기가 시공팀(``team == CONSTRUCTION``)으로 한 번 더
좁힌다(:mod:`foms.services.installer_dayoff`). 응답은 ``{"success", "data", "error"}``.
"""
from __future__ import annotations

import importlib
import logging
from typing import Any

from flask import Blueprint, g, jsonify, request

from db import get_db
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_SHIPMENT,
    invalidate_dashboard_families,
)
from foms.services.installer_dayoff import DayoffError, cancel_request, create_request, request_view, worker_view
from foms.services.security_log_writer import record_security_log as log_access

logger = logging.getLogger(__name__)

installer_dayoff_bp = Blueprint("installer_dayoff", __name__)


def ok(data: Any, status: int = 200):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def fail(status: int, error: str):
    return jsonify({"success": False, "data": None, "error": error}), status


#: 알림 모듈 — 알림을 보낼 때 이름으로 불러, 부르지 못해도 취소는 그대로 남긴다.
_NOTICES_MODULE = "foms.services.notifications.installer_notices"
MSG_LOGIN = "다시 로그인해 주세요."


def current_user() -> Any:
    """로그인한 사람(요청 앞단 :mod:`foms.platform.http` 가 붙인 ``g.current_user``). 없거나 쉬는 계정이면 None."""
    user = getattr(g, "current_user", None)
    return None if user is None or getattr(user, "is_active", None) is False else user


def _notify_shipment(req: Any, actor_user_id: Any) -> None:
    """받은 휴무를 취소했다고 출고팀에 알린다(커밋 뒤). 실패해도 취소는 그대로 둔다."""
    try:
        importlib.import_module(_NOTICES_MODULE).notify_dayoff_canceled(get_db(), req, actor_user_id=actor_user_id)
    except Exception:
        logger.exception("[INSTALLER_DAYOFF] notify failed id=%s", getattr(req, "id", None))


def _invalidate_caches() -> None:
    """받은 휴무가 빠진 뒤 출고 화면 캐시 비우기(실패는 로그만)."""
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_SHIPMENT, DASHBOARD_FAMILY_ORDERS)
    except Exception:
        logger.warning("[INSTALLER_DAYOFF] cache invalidate failed", exc_info=True)


@installer_dayoff_bp.route("/api/construction/dayoff", methods=["GET"])
def dayoff_view():
    """내 휴무 화면 자료."""
    user = current_user()
    if user is None:
        return fail(401, MSG_LOGIN)
    try:
        return ok(worker_view(get_db(), user))
    except DayoffError as exc:
        return fail(exc.status_code, exc.message)


@installer_dayoff_bp.route("/api/construction/dayoff", methods=["POST"])
def dayoff_create():
    """휴무 신청 — 7일 규칙 · 겹치는 날 검사, 한 달 4번 이상은 ``warning`` 만."""
    user = current_user()
    if user is None:
        return fail(401, MSG_LOGIN)
    payload = request.get_json(silent=True) or {}
    db = get_db()
    try:
        result = create_request(db, user=user, dates=payload.get("dates"), memo=payload.get("memo"))
        db.commit()
    except DayoffError as exc:
        db.rollback()
        return fail(exc.status_code, exc.message)
    except Exception:
        db.rollback()
        logger.exception("[INSTALLER_DAYOFF] create failed")
        return fail(500, "휴무 신청을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.")
    req_view = result["request"]
    log_access(f"휴무 신청 {req_view['worker_name']} {', '.join(req_view['dates'])}", int(user.id),
               action="INSTALLER_DAYOFF_REQUEST", target_type="installer_dayoff", target_id=req_view["id"])
    return ok(result, 201)


@installer_dayoff_bp.route("/api/construction/dayoff/<int:request_id>/cancel", methods=["POST"])
def dayoff_cancel(request_id: int):
    """본인 신청 취소 — 받은 휴무면 출고 설정에서도 빠진다(이미 취소한 것은 그대로 돌려준다)."""
    user = current_user()
    if user is None:
        return fail(401, MSG_LOGIN)
    db = get_db()
    try:
        req, replayed, was_approved = cancel_request(db, request_id=request_id, actor=user)
        db.commit()
    except DayoffError as exc:
        db.rollback()
        return fail(exc.status_code, exc.message)
    except Exception:
        db.rollback()
        logger.exception("[INSTALLER_DAYOFF] cancel failed id=%s", request_id)
        return fail(500, "취소하지 못했습니다. 잠시 뒤 다시 해 주세요.")
    if was_approved:
        _invalidate_caches()
        _notify_shipment(req, user.id)
    log_access(f"휴무 신청 취소 {req.worker_name}", int(user.id), action="INSTALLER_DAYOFF_CANCEL",
               target_type="installer_dayoff", target_id=request_id, detail={"replayed": replayed})
    return ok({"request": request_view(req), "replayed": replayed})


__all__ = ["installer_dayoff_bp"]
