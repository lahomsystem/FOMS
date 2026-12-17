"""출고 담당 휴무 신청 처리 JSON API(설계서 ``docs/specs/2026-12-17-installer-dayoff-and-notices_SPEC.md`` §1).

Blueprint ``shipment_dayoff_bp``:

- ``GET  /api/shipment/dayoff?status=WAITING|ALL`` — 신청 목록(``waiting_count`` · 달 횟수 · 그날 잡힌 시공 수).
- ``POST /api/shipment/dayoff/<id>/approve`` — 받아 주기(출고 설정 그 기사님 ``off_dates`` 에 더하고 버전 +1).
- ``POST /api/shipment/dayoff/<id>/reject`` — ``{reason}`` 안 됨(까닭 필수).

권한은 출고 설정 저장과 같은 정책 ``SHIPMENT_REFERENCE``(출고팀 · 관리자)를 처리기가 직접 판정한다(읽기는 쓰기 가드에 닿지
않으므로). 받아 주기 · 안 됨이 커밋된 뒤에만 기사님 알림(:func:`notify_dayoff_decided`)을 부르고, 알림 실패는 로그만 남긴다.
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
from foms.services.installer_dayoff import (
    DayoffError,
    approve_request,
    reject_request,
    request_view,
    shipment_list,
)
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy, normalize_team, team_has_capability
from foms.services.security_log_writer import record_security_log as log_access
from foms.services.shipment_reference import SHIPMENT_REFERENCE_POLICY_ID

logger = logging.getLogger(__name__)

shipment_dayoff_bp = Blueprint("shipment_dayoff", __name__)

#: 알림 모듈(다른 일꾼 몫) — 이름으로 늦게 불러 층 의존 래칫(함수 안 ``import`` 문)에 걸리지 않게 한다.
_NOTICES_MODULE = "foms.services.notifications.installer_notices"


def ok(data: Any, status: int = 200):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def fail(status: int, error: str):
    return jsonify({"success": False, "data": None, "error": error}), status


def _shipment_user():
    """출고 설정 저장과 같은 권한(출고팀 · 관리자). ``(user, None)`` 또는 ``(None, 거부 응답)``."""
    user = getattr(g, "current_user", None)
    decision = evaluate_policy(POLICY_REGISTRY[SHIPMENT_REFERENCE_POLICY_ID], user)
    if not decision.allowed:
        return None, fail(decision.status, decision.reason or "출고 담당만 처리할 수 있습니다.")
    # 정책은 MANAGER 를 팀과 상관없이 통과시킨다 — 휴무 받아 주기는 출고 쪽 팀장만(시공팀 팀장이 자기 팀 휴무를 받아 주면 안 된다).
    if str(getattr(user, "role", "") or "").upper() == "MANAGER" and not team_has_capability(
        normalize_team(getattr(user, "team", None)), POLICY_REGISTRY[SHIPMENT_REFERENCE_POLICY_ID].teams
    ):
        return None, fail(403, "출고 담당만 처리할 수 있습니다.")
    return user, None


def _notify(req: Any, actor_user_id: Any) -> None:
    """커밋 뒤 기사님 알림 — 실패해도 처리 결과는 그대로 둔다."""
    try:
        importlib.import_module(_NOTICES_MODULE).notify_dayoff_decided(get_db(), req, actor_user_id=actor_user_id)
    except Exception:
        logger.exception("[INSTALLER_DAYOFF] notify failed id=%s", getattr(req, "id", None))


def _invalidate_caches() -> None:
    """출고 설정이 바뀐 뒤 대시보드 캐시 비우기(실패는 로그만)."""
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_SHIPMENT, DASHBOARD_FAMILY_ORDERS)
    except Exception:
        logger.warning("[INSTALLER_DAYOFF] cache invalidate failed", exc_info=True)


@shipment_dayoff_bp.route("/api/shipment/dayoff", methods=["GET"])
def dayoff_list():
    """신청 목록 — ``status=WAITING``(기본) 또는 ``ALL``."""
    _user, denied = _shipment_user()
    if denied:
        return denied
    status = "ALL" if (request.args.get("status") or "").strip().upper() == "ALL" else "WAITING"
    return ok(shipment_list(get_db(), status))


def _decide(request_id: int, action: str):
    """받아 주기 · 안 됨 공통 — 커밋, 처음 처리한 때만 캐시 비우기 · 알림."""
    user, denied = _shipment_user()
    if denied:
        return denied
    db = get_db()
    try:
        if action == "approve":
            req, replayed = approve_request(db, request_id=request_id, actor_user_id=user.id)
        else:
            reason = (request.get_json(silent=True) or {}).get("reason")
            req, replayed = reject_request(db, request_id=request_id, actor_user_id=user.id, reason=reason)
        db.commit()
    except DayoffError as exc:
        db.rollback()
        return fail(exc.status_code, exc.message)
    except Exception:
        db.rollback()
        logger.exception("[INSTALLER_DAYOFF] %s failed id=%s", action, request_id)
        return fail(500, "처리하지 못했습니다. 잠시 뒤 다시 해 주세요.")
    log_access(f"휴무 신청 {'받아 주기' if action == 'approve' else '안 됨'} {req.worker_name}", int(user.id),
               action=f"INSTALLER_DAYOFF_{action.upper()}", target_type="installer_dayoff", target_id=request_id,
               detail={"replayed": replayed})
    if not replayed:
        if action == "approve":
            _invalidate_caches()
        _notify(req, user.id)
    return ok({"request": request_view(req), "replayed": replayed})


@shipment_dayoff_bp.route("/api/shipment/dayoff/<int:request_id>/approve", methods=["POST"])
def dayoff_approve(request_id: int):
    """받아 주기."""
    return _decide(request_id, "approve")


@shipment_dayoff_bp.route("/api/shipment/dayoff/<int:request_id>/reject", methods=["POST"])
def dayoff_reject(request_id: int):
    """안 됨(까닭 필수)."""
    return _decide(request_id, "reject")


__all__ = ["shipment_dayoff_bp"]
