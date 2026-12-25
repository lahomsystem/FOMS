"""협력사가 바란 시공일을 받아들이거나 되돌린다."""

from __future__ import annotations

import logging
from typing import Any

from flask import jsonify, request, session

from foms.core.auth import get_user_by_id, log_access
from foms.core.db import get_db
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.orders.construction_schedule import (
    ScheduleConflict,
    ScheduleInputError,
    confirm_partner_request,
    finalize_schedule_notifications,
    one_day_move_applies,
    revert_to_partner_request,
    validate_schedule_input,
    write_construction_schedule,
)
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.revision import lock_order_row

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
        order = lock_order_row(db, order_id)
        if order is None or getattr(order, "deleted_at", None) is not None:
            db.rollback()
            return _error("주문을 찾을 수 없습니다.", 404, "NOT_FOUND")
        if partner_only and not getattr(order, "partner_org_id", None):
            db.rollback()
            return _error("주문을 찾을 수 없습니다.", 404, "NOT_FOUND")
        if revert:
            result = revert_to_partner_request(db, order, user)
        elif partner_only:
            result = confirm_partner_request(db, order, user, date=body.get("date"), time=body.get("time"))
        else:
            date, time = validate_schedule_input(body.get("date"), body.get("time"))
            # from_date: 시공일이 둘 이상인 주문에서 화면이 고른 옮길 날(스위치가 꺼져 있으면 무시된다).
            # 날짜만 보낸 화면(영업 '내 할 일')이 적어 둔 시공시간을 지우지 않게, time 칸이 없으면 그대로 둔다.
            result = write_construction_schedule(db, order, user, date=date, time=time,
                                                 keep_existing_time="time" not in body,
                                                 from_date=body.get("from_date"))
        hope = ((order.structured_data or {}).get("partner_intake") or {}).get("requested_construction") or {}
        context = order_audit_context(order)
        log_access(
            describe_field_change(order_id=order.id, field="scheduled_date", before=result.before_date,
                                  after=result.date, has_before=True, **context),
            getattr(user, "id", None),
            auto_commit=False,
            action="ORDER_FIELD_UPDATED", target_type="order", target_id=int(order.id),
            detail={"field": "scheduled_date", "before": result.before_date, "after": result.date,
                    "time": result.time, "source": source, "change_set": result.change_set_id,
                    "change_count": result.change_count, **context},
        )
        db.commit()
    except ScheduleInputError as exc:
        db.rollback()
        return _error(str(exc), 400, "INVALID")
    except ScheduleConflict as exc:
        db.rollback()
        return _error(str(exc), 409, "NOT_SCHEDULED" if revert else "ALREADY_SCHEDULED")
    except Exception:  # noqa: BLE001 — 롤백 뒤 500
        db.rollback()
        logger.exception("[CONSTRUCTION_SCHEDULE] 저장 실패 order=%s", order_id)
        return _error("시공일을 저장하지 못했어요. 잠시 뒤 다시 해 주세요.", 500, "SERVER_ERROR")

    finalize_schedule_notifications(db, result)
    hope_date = str((hope if isinstance(hope, dict) else {}).get("date") or "")
    # 화면이 저장 뒤 "어느 날을 옮길까요" 고르기 · 달력을 다시 맞춘다(설계서 2026-11-21 8절).
    saved_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    split = one_day_move_applies(saved_sd)
    return jsonify({"success": True, "error": None, "data": {
        "order_id": int(order_id), "date": result.date, "time": result.time,
        "before_date": result.before_date, "moved": bool(hope_date) and hope_date != result.date,
        "change_reason_required": result.reason_required, "change_set": result.change_set_id,
        "from_date": result.from_date, "all_construction_dates": all_construction_dates(saved_sd),
        "split": split,
    }})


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
