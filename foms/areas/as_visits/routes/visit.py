"""방문일 잡기 · 출발 · 완료 · 다시 열기 · 접수 취소 주소."""

import datetime
from typing import Any

from flask import jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import load_active_order, read_idempotency_key, run_command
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
from foms.areas.as_visits.service.receipts import hash_request, hash_scope
from foms.areas.as_visits.service.save import audit_as, invalidate_shipment_asrec_caches
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required


def _move_visit(db: Session, order_id: int, user_id: Any, data: dict[str, Any], visit_date: str) -> None:
    """방문일을 적는다. 날짜가 비었으면 잡아 둔 방문일을 지운다."""
    if not visit_date:
        unschedule_as_cycle(
            db, order_id=order_id, actor_user_id=user_id,
            reason=str(data.get("reason") or "방문일 취소"),
            cycle_id=data.get("cycle_id"),
            scope_hash=hash_scope("AS_UNSCHEDULE", order_id),
            request_hash=hash_request(data), idempotency_key=read_idempotency_key(data),
            legacy_bridge=True,
        )
        return
    schedule_as_cycle(
        db, order_id=order_id, actor_user_id=user_id, visit_date=visit_date,
        visit_time=data.get("visit_time", ""), cycle_id=data.get("cycle_id"),
        scope_hash=hash_scope("AS_SCHEDULE", order_id),
        request_hash=hash_request(data), idempotency_key=read_idempotency_key(data),
        sd_hook=lambda sd: append_system_log(sd, text=f"방문일 확정: {visit_date}"),
        legacy_bridge=True,
    )


@login_required
@erp_edit_required
def api_as_schedule(order_id):
    """AS 방문일 확정: current cycle 에 방문 날짜/시각 transition 기록(빈 날짜는 unschedule)."""
    db = get_db()
    order, err = load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    visit_date = str(data.get("visit_date") or "").strip()
    user_id = session.get("user_id")

    if visit_date:
        try:
            # 저장 전 형식 검증. 검증 없이 두면 임의 문자열이 schedule.as_visit.date 와
            # 영구(append-only) 타임라인 문구로 함께 굳는다. 형식 오류는 400(409는 낙관/무결성).
            datetime.datetime.strptime(visit_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({
                "success": False, "message": "방문일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}), 400

    failed = run_command(db, lambda: _move_visit(db, order_id, user_id, data, visit_date))
    if failed:
        return failed
    message = f"AS 방문일이 {visit_date}로 확정되었습니다." if visit_date else "AS 방문일이 취소되었습니다."

    audit_as(order, "AS_SCHEDULED" if visit_date else "AS_SCHEDULE_CANCELED", user_id,
              note=visit_date, extra={"visit_date": visit_date})
    db.commit()
    invalidate_shipment_asrec_caches("api_as_schedule")
    return jsonify({"success": True, "message": message, "visit_date": visit_date})


@login_required
@erp_edit_required
def api_as_start(order_id):
    """AS 시작: current RECEIVED cycle 을 IN_PROGRESS 로 전이(사유/설명 기록)."""
    db = get_db()
    order, err = load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    failed = run_command(db, lambda: start_as_cycle(
        db, order_id=order_id, actor_user_id=user_id,
        reason=str(data.get("reason") or ""), description=str(data.get("description") or ""),
        cycle_id=data.get("cycle_id"), scope_hash=hash_scope("AS_START", order_id),
        request_hash=hash_request(data), idempotency_key=read_idempotency_key(data),
    ))
    if failed:
        return failed
    audit_as(order, "AS_STARTED", user_id, note=str(data.get("reason") or "") or None,
              extra={"reason": str(data.get("reason") or "") or None})
    db.commit()
    invalidate_shipment_asrec_caches("api_as_start")
    return jsonify({"success": True, "message": "AS가 시작되었습니다.", "new_status": order.status})


@login_required
@erp_edit_required
def api_as_complete(order_id):
    """AS 완료: current IN_PROGRESS cycle 을 COMPLETED 로 종결(완료 메모·완료일 기록)."""
    db = get_db()
    order, err = load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    failed = run_command(db, lambda: complete_as_cycle(
        db, order_id=order_id, actor_user_id=user_id, note=str(data.get("note") or ""),
        cycle_id=data.get("cycle_id"), scope_hash=hash_scope("AS_COMPLETE", order_id),
        request_hash=hash_request(data), idempotency_key=read_idempotency_key(data),
        sd_hook=lambda sd: append_system_log(sd, text="AS 완료"),
        legacy_bridge=True,
    ))
    if failed:
        return failed
    audit_as(order, "AS_COMPLETED", user_id, note=str(data.get("note") or "") or None)
    db.commit()
    invalidate_shipment_asrec_caches("api_as_complete")
    return jsonify({"success": True, "message": "AS가 완료되었습니다.", "new_status": order.status})


@login_required
@erp_edit_required
def api_as_reopen(order_id):
    """AS 재개봉: 오완료된 current COMPLETED cycle 을 같은 cycle 로 RECEIVED 로 되돌린다."""
    db = get_db()
    order, err = load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json() or {}
    user_id = session.get("user_id")
    failed = run_command(db, lambda: reopen_as_cycle(
        db, order_id=order_id, actor_user_id=user_id,
        reason=str(data.get("reason") or ""), cycle_id=data.get("cycle_id"),
        scope_hash=hash_scope("AS_REOPEN", order_id),
        request_hash=hash_request(data), idempotency_key=read_idempotency_key(data),
        sd_hook=lambda sd: append_system_log(sd, text="AS 완료 취소"),
    ))
    if failed:
        return failed
    audit_as(order, "AS_REOPENED", user_id, note=str(data.get("reason") or "") or None,
              extra={"reason": str(data.get("reason") or "") or None})
    db.commit()
    invalidate_shipment_asrec_caches("api_as_reopen")
    return jsonify({"success": True, "message": "AS가 재개봉되었습니다.", "new_status": order.status})


def _cancel_fail(message: str, status: int):
    """취소하지 못한 까닭을 알리는 답."""
    return jsonify({"success": False, "data": None, "error": message}), status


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
    order, err = load_active_order(db, order_id)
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
    failed = run_command(db, lambda: cancel_as_cycle(
        db, order_id=order_id, actor_user_id=user_id, reason=reason,
        actor_name=(getattr(user, "name", None) or getattr(user, "username", None) or ""),
        cycle_id=data.get("cycle_id"), scope_hash=hash_scope("AS_CANCEL", order_id),
        request_hash=hash_request(data), idempotency_key=read_idempotency_key(data),
    ), answer=_cancel_fail, otherwise="AS 접수를 취소하지 못했습니다. 잠시 뒤 다시 해 주세요.")
    if failed:
        return failed
    audit_as(order, "AS_CANCELLED", user_id, note=reason, extra={"reason": reason})
    db.commit()
    invalidate_shipment_asrec_caches("api_as_cancel")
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
