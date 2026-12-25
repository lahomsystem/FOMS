"""협력사가 바란 시공일을 받아들이거나 되돌린다."""

from __future__ import annotations

import logging
from typing import Any

from flask import jsonify, request, session

from foms.areas.ship_board.service.request_board_save import (
    OrderNotFound,
    save_schedule,
    saved_view,
)
from foms.core.auth import get_user_by_id
from foms.core.db import get_db
from foms.services.orders.construction_schedule import (
    ScheduleConflict,
    ScheduleInputError,
    finalize_schedule_notifications,
)
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy

logger = logging.getLogger("foms.api.shipment.partner_request")
_SOURCE_BOARD = "shipment_partner_board"
_SOURCE_ORDER = "order_construction_schedule"
_SOURCE_REVERT = "shipment_partner_board_revert"


def _error(message: str, status: int, code: str = "") -> tuple[Any, int]:
    return jsonify({"success": False, "data": None, "error": message, "message": message, "code": code}), status


def _gate():
    user = get_user_by_id(session.get("user_id")) if session.get("user_id") else None
    decision = evaluate_policy(POLICY_REGISTRY["CONSTRUCTION_SCHEDULE_EDIT"], user)
    if not decision.allowed:
        return user, _error(decision.reason, decision.status, decision.code)
    return user, None


def _save(order_id: int, source: str, *, partner_only: bool, revert: bool = False):
    user, denied = _gate()
    if denied is not None:
        return denied
    body = request.get_json(silent=True) or {}
    db = get_db()
    try:
        order, result, hope_date = save_schedule(db, order_id, user, body, source, partner_only=partner_only, revert=revert)
    except OrderNotFound:
        db.rollback()
        return _error("주문을 찾을 수 없습니다.", 404, "NOT_FOUND")
    except ScheduleInputError as exc:
        db.rollback()
        return _error(str(exc), 400, "INVALID")
    except ScheduleConflict as exc:
        db.rollback()
        return _error(str(exc), 409, "NOT_SCHEDULED" if revert else "ALREADY_SCHEDULED")
    except Exception:  # noqa: BLE001 — 무엇이 터져도 되감고 화면이 읽을 수 있는 500 을 준다
        db.rollback()
        logger.exception("[CONSTRUCTION_SCHEDULE] 저장 실패 order=%s", order_id)
        return _error("시공일을 저장하지 못했어요. 잠시 뒤 다시 해 주세요.", 500, "SERVER_ERROR")

    finalize_schedule_notifications(db, result)
    return jsonify({"success": True, "error": None, "data": saved_view(order_id, order, result, hope_date)})


def api_confirm_partner_request(order_id: int):
    """협력사 희망 판 [확정] — 확정 대기 협력사 주문에 첫 시공일을 쓴다(이미 있으면 409)."""
    return _save(order_id, _SOURCE_BOARD, partner_only=True)


def api_set_construction_schedule(order_id: int):
    """시공일 · 시공시간 정하기 · 바꾸기(출고팀 주문 화면). 바꾸면 응답의 ``change_reason_required`` 로 사유를 받는다."""
    return _save(order_id, _SOURCE_ORDER, partner_only=False)


def api_revert_partner_request(order_id: int):
    """'최근 정한 기록' [되돌리기] — 협력사 주문의 시공일을 지워 희망 판(확정 대기)으로 돌린다."""
    return _save(order_id, _SOURCE_REVERT, partner_only=True, revert=True)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment.api_confirm_partner_request": api_confirm_partner_request,
    "erp_shipment.api_set_construction_schedule": api_set_construction_schedule,
    "erp_shipment.api_revert_partner_request": api_revert_partner_request,
}
