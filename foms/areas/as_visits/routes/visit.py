"""방문일 잡기 · 출발 · 완료 · 다시 열기 · 접수 취소 주소."""

import datetime
import logging

from flask import jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _as_error_response, _idempotency_key, _load_active_order
from foms.areas.as_visits.service.cancel_policy import CANCEL_FORBIDDEN_MESSAGE, user_may_cancel_as
from foms.areas.as_visits.service.cycle_cancel import CANCEL_REASON_MAX, cancel_as_cycle
from foms.areas.as_visits.service.cycle_steps import (
    complete_as_cycle,
    reopen_as_cycle,
    schedule_as_cycle,
    start_as_cycle,
    unschedule_as_cycle,
)
from foms.areas.as_visits.service.cycle_view import current_cycle_ordinal
from foms.areas.as_visits.service.log import append_system_log
from foms.areas.as_visits.service.receipts import _request_hash, _scope_hash
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders.revision import RevisionError

logger = logging.getLogger("foms.api.cs.as_orders")


@login_required
@erp_edit_required
def api_as_schedule(order_id):
    """AS 방문일 확정: current cycle 에 방문 날짜/시각 transition 기록(빈 날짜는 unschedule)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    visit_date = str(data.get("visit_date") or "").strip()
    visit_time = data.get("visit_time", "")
    user_id = session.get("user_id")

    if visit_date:
        try:
            # 저장 전 형식 검증. 검증 없이 두면 임의 문자열이 schedule.as_visit.date 와
            # 영구(append-only) 타임라인 문구로 함께 굳는다. 형식 오류는 400(409는 낙관/무결성).
            datetime.datetime.strptime(visit_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({
                "success": False, "message": "방문일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}), 400

    try:
        if not visit_date:
            unschedule_as_cycle(
                db, order_id=order_id, actor_user_id=user_id,
                reason=str(data.get("reason") or "방문일 취소"),
                cycle_id=data.get("cycle_id"),
                scope_hash=_scope_hash("AS_UNSCHEDULE", order_id),
                request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
                legacy_bridge=True,
            )
            message, result_date = "AS 방문일이 취소되었습니다.", ""
        else:
            schedule_as_cycle(
                db, order_id=order_id, actor_user_id=user_id, visit_date=visit_date,
                visit_time=visit_time, cycle_id=data.get("cycle_id"),
                scope_hash=_scope_hash("AS_SCHEDULE", order_id),
                request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
                sd_hook=lambda sd: append_system_log(sd, text=f"방문일 확정: {visit_date}"),
                legacy_bridge=True,
            )
            message, result_date = f"AS 방문일이 {visit_date}로 확정되었습니다.", visit_date
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return _as_error_response(db, exc)

    _audit_as(order, "AS_SCHEDULED" if result_date else "AS_SCHEDULE_CANCELED", user_id,
              note=str(result_date or ""), extra={"visit_date": result_date})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_schedule")
    return jsonify({"success": True, "message": message, "visit_date": result_date})


@login_required
@erp_edit_required
def api_as_start(order_id):
    """AS 시작: current RECEIVED cycle 을 IN_PROGRESS 로 전이(사유/설명 기록)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    try:
        start_as_cycle(
            db, order_id=order_id, actor_user_id=user_id,
            reason=str(data.get("reason") or ""), description=str(data.get("description") or ""),
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("AS_START", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
        )
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return _as_error_response(db, exc)
    _audit_as(order, "AS_STARTED", user_id, note=str(data.get("reason") or "") or None,
              extra={"reason": str(data.get("reason") or "") or None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_start")
    return jsonify({"success": True, "message": "AS가 시작되었습니다.", "new_status": order.status})


@login_required
@erp_edit_required
def api_as_complete(order_id):
    """AS 완료: current IN_PROGRESS cycle 을 COMPLETED 로 종결(완료 메모·완료일 기록)."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    try:
        complete_as_cycle(
            db, order_id=order_id, actor_user_id=user_id, note=str(data.get("note") or ""),
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("AS_COMPLETE", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
            sd_hook=lambda sd: append_system_log(sd, text="AS 완료"),
            legacy_bridge=True,
        )
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return _as_error_response(db, exc)
    _audit_as(order, "AS_COMPLETED", user_id, note=str(data.get("note") or "") or None)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_complete")
    return jsonify({"success": True, "message": "AS가 완료되었습니다.", "new_status": order.status})


@login_required
@erp_edit_required
def api_as_reopen(order_id):
    """AS 재개봉: 오완료된 current COMPLETED cycle 을 같은 cycle 로 RECEIVED 로 되돌린다."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    try:
        reopen_as_cycle(
            db, order_id=order_id, actor_user_id=user_id,
            reason=str(data.get("reason") or ""), cycle_id=data.get("cycle_id"),
            scope_hash=_scope_hash("AS_REOPEN", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
            sd_hook=lambda sd: append_system_log(sd, text="AS 완료 취소"),
        )
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return _as_error_response(db, exc)
    _audit_as(order, "AS_REOPENED", user_id, note=str(data.get("reason") or "") or None,
              extra={"reason": str(data.get("reason") or "") or None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_reopen")
    return jsonify({"success": True, "message": "AS가 재개봉되었습니다.", "new_status": order.status})


def _cancel_fail(message: str, status: int):
    """취소하지 못한 까닭을 알리는 답."""
    return jsonify({"success": False, "data": None, "error": message}), status


def _cancel_error(db: Session, exc: Exception):
    """되돌린 뒤의 오류 답. 계약 위반은 409, 그 밖은 500 이다(다른 AS 명령과 같은 갈래)."""
    db.rollback()
    if isinstance(exc, (ValueError, RevisionError)):
        return _cancel_fail(str(exc), 409)
    logger.error("AS cancel failed", exc_info=True)
    return _cancel_fail(str(exc), 500)


@login_required
@erp_edit_required
def api_as_cancel(order_id: int):
    """AS 접수 취소: 잘못 접수한 현재 건(접수 상태)을 걷어 내고 주문을 접수 전 모습으로 되돌린다.

    관리자 · CS 능력(회계팀 포함)만, 사유 필수.
    처리 중 · 완료된 AS, 열린 AS 도면 요청이 걸린 건, 접수 전 상태를 알 수 없는 건은 409 로 막는다.
    사유가 비었거나 500자를 넘으면 400. AS 방 · 협력사에는 알리지 않는다.

    Args:
        order_id: 대상 주문 PK. 본문 ``{reason}``(필수) · ``cycle_id``(선택 — 현재 건과 같아야 한다).

    Returns:
        ``{success, data: {order_id, new_status, cycle_no, mutation_version}, error}``.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return _cancel_fail("주문을 찾을 수 없습니다.", 404)
    data = request.get_json(silent=True) or {}
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    if not user_may_cancel_as(user):
        return _cancel_fail(CANCEL_FORBIDDEN_MESSAGE, 403)
    reason = str(data.get("reason") or "").strip()
    if not reason:
        return _cancel_fail("취소 사유를 적어 주세요.", 400)
    if len(reason) > CANCEL_REASON_MAX:
        return _cancel_fail(f"취소 사유는 {CANCEL_REASON_MAX}자까지 적을 수 있어요.", 400)
    try:
        cancel_as_cycle(
            db, order_id=order_id, actor_user_id=user_id, reason=reason,
            actor_name=(getattr(user, "name", None) or getattr(user, "username", None) or ""),
            cycle_id=data.get("cycle_id"), scope_hash=_scope_hash("AS_CANCEL", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
        )
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return _cancel_error(db, exc)
    _audit_as(order, "AS_CANCELLED", user_id, note=reason, extra={"reason": reason})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_cancel")
    return jsonify({
        "success": True,
        "data": {
            "order_id": order_id,
            "new_status": order.status,
            "cycle_no": current_cycle_ordinal(order.structured_data or {}),
            "mutation_version": getattr(order, "mutation_version", None),
        },
        "error": None,
    })
