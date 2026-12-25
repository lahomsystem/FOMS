"""도면 고치기의 주소."""

from __future__ import annotations

import logging
from typing import Any, Callable

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.drawing_fix.service.fix import announce_reject, write_fix, write_request
from foms.areas.drawing_fix.service.marks import FixRefusal
from foms.areas.drawing_fix.service.requests import RequestRefusal
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.orders.revision import RevisionError
from foms.services.production import floor_alarm

logger = logging.getLogger(__name__)

_SAVE_FAILED = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."
_NOT_FOUND = "주문을 찾을 수 없어요."


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _save(write: Callable[[Any, Any], dict[str, Any]], *, refusals: tuple[type[Exception], ...],
          log: tuple[Any, ...]) -> tuple[dict[str, Any], Any]:
    """요청 몸을 읽어 쓰고 커밋한다. 막히면 되감고 거절 답을 만든다.

    Args:
        write: DB 세션과 요청 몸을 받아 잠근 주문 위에서 판정하고 쓰는 함수. 바뀐 것이 있으면 ``changed`` 가 참이다.
        refusals: 거절 답으로 바꿀 예외. 여기 없는 예외는 그대로 올라간다.
        log: 저장에 실패하면 남길 글과 그 안에 넣을 값.

    Returns:
        ``(쓴 결과, 거절 답)``. 잘 끝났으면 거절 답이 None 이다.
    """
    db = get_db()
    payload = request.get_json(silent=True) or {}
    try:
        result = write(db, payload)
        if result["changed"]:
            db.commit()
            floor_alarm.flush(db)  # 생산 현장 알람 — 커밋 뒤(자기 커밋 · 예외 없음)
        else:
            db.rollback()  # 잠금만 풀고 쓰기 · 버전 · 이벤트는 건드리지 않는다(같은 요청이 또 온 경우)
    except refusals as refusal:
        db.rollback()
        return {}, _fail(refusal.status, refusal.code, refusal.message)
    except LookupError:
        db.rollback()
        return {}, _fail(404, "NOT_FOUND", _NOT_FOUND)
    except (RevisionError, SQLAlchemyError) as exc:
        db.rollback()
        logger.exception(*log, exc)
        return {}, _fail(500, "SAVE_FAILED", _SAVE_FAILED)
    return result, None


def _done(result: dict[str, Any], shown: str):
    """바뀌었으면 도면 · 생산 화면 캐시를 비우고, ``shown`` 칸을 실어 답한다."""
    order = result["order"]
    if result["changed"]:
        invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION))
    data = {"changed": result["changed"], shown: result[shown], "mutation_version": int(order.mutation_version or 0)}
    return jsonify({"success": True, "data": data, "error": None})


def _handle(order_id: int, *, starting: bool):
    """시작 · 취소 공통 — 로그인 없음 401 · 권한 403 · 단계 · 지금 도면 아님 409 · 없는 주문 404."""
    user = getattr(g, "current_user", None)  # before_request(_set_current_user) — 비활성 · 끊긴 세션은 이미 비웠다
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    result, failed = _save(lambda db, payload: write_fix(db, user, order_id, payload, starting=starting), refusals=(FixRefusal,),
                           log=("[DRAWING_FIX] order %s start=%s: %s", order_id, starting))
    return failed or _done(result, "fixing")


def api_drawing_fix_start(order_id: int):
    """[수정 시작] — 고른 도면을 고치는 중으로 표시(공장에서 그 도면만 막힘)."""
    return _handle(order_id, starting=True)


def api_drawing_fix_stop(order_id: int):
    """[수정 취소] — 고른 도면의 고치는 중 표시를 지움(공장에서 다시 작업 가능)."""
    return _handle(order_id, starting=False)


def _handle_request(order_id: int, rid: str, *, rejecting: bool):
    """반려 · 반영 완료 공통 — 로그인 없음 401 · 권한 403 · 사유 400 · 없는 요청 404 · 닫힌 요청 409 · 없는 주문 404."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    result, failed = _save(lambda db, payload: write_request(db, user, order_id, rid, payload, rejecting=rejecting),
                           refusals=(FixRefusal, RequestRefusal),
                           log=("[DRAWING_FIX] order %s request %s reject=%s: %s", order_id, rid, rejecting))
    if failed:
        return failed
    if result["notification"] is not None:
        announce_reject(get_db(), result["order"], user, result["notification"])
    return _done(result, "request")


def api_drawing_fix_request_reject(order_id: int, rid: str):
    """공장 요청 [요청 반려] — 사유를 적고 닫는다(그 도면 막힘이 풀리고 요청한 사람에게 알림)."""
    return _handle_request(order_id, rid, rejecting=True)


def api_drawing_fix_request_check(order_id: int, rid: str):
    """공장 요청 [반영 완료] · [완료 해제] — 수정본을 보낼 수 있게 표시만(막힘은 수정본이 갈 때까지 그대로)."""
    return _handle_request(order_id, rid, rejecting=False)
