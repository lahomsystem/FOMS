"""시공자가 쉬는 날을 신청하는 주소."""

from __future__ import annotations

import importlib
import logging
from typing import Any

from flask import g, request

from foms.areas.dayoff.routes.answers import fail, ok
from foms.areas.dayoff.service.requests import (
    DayoffError,
    cancel_request,
    create_request,
    request_view,
    worker_view,
)
from foms.core.auth import log_access
from foms.core.cache import (
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_SHIPMENT,
    invalidate_dashboard_families,
)
from foms.core.db import get_db

logger = logging.getLogger("foms.api.construction.dayoff")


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


def dayoff_view():
    """내 휴무 화면 자료."""
    user = current_user()
    if user is None:
        return fail(401, MSG_LOGIN)
    try:
        return ok(worker_view(get_db(), user))
    except DayoffError as exc:
        return fail(exc.status_code, exc.message)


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


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_dayoff.dayoff_view": dayoff_view,
    "installer_dayoff.dayoff_create": dayoff_create,
    "installer_dayoff.dayoff_cancel": dayoff_cancel,
}
