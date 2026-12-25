"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from typing import Any

from flask import jsonify, request, session

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.order_write_helpers import (
    _current_production_run,
    _hold_active,
    _hold_block_response,
    _request_hash,
    _scope_hash,
    _stage_quest_block,
    _transition_error_response,
)
from foms.areas.production_base.service.part_access import START_LEAD_ONLY_MESSAGE
from foms.areas.production_base.service.start_run import started_event
from foms.areas.production_steps.queries.orders import _drawing_block_response
from foms.areas.production_steps.routes.orders_gates import (
    _final_drawing_block_response,
    _idempotency_key,
    _production_steps_edit_required,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_START
from foms.areas.production_steps.service.order_changes import _apply_start_side_effects
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.confirm_drawing_gate import (
    confirm_exit_block,
    revision_in_flight_block,
)
from foms.services.orders.gate_helpers import (
    idempotency_receipt_exists as _idempotency_receipt_exists,
)
from foms.services.orders.gate_helpers import punch_or_return as _punch_or_return
from foms.services.orders.order_transition_service import (
    TransitionError,
    transition_order,
)
from foms.services.orders.revision import (
    RevisionError,
    execute_order_mutation,
    lock_order_row,
)
from foms.services.orders.state_axes import read_main_stage
from models import Order


@login_required
@_production_steps_edit_required
@lead_or_admin_required(START_LEAD_ONLY_MESSAGE)  # 주문 전체 단추 = 반장 · 관리자(2026-11-29 답 54, 첫 카드 시작은 카드 쓰기 길)
def api_production_start(order_id):
    """제작 시작 — 제작대기(단계 + run 없음) 주문에 current IN_PROGRESS run 을 연다.

    2026-09-17 부터 고객 컨펌 승인이 단계를 CONFIRM→PRODUCTION 으로 넘기므로 제작대기 =
    "PRODUCTION 이면서 current run 없음" 이 기본이다. 단계별 경로:

    (a) PRODUCTION·run 없음 — 단계는 그대로, ``execute_order_mutation``(REV-00) 안에서
        history("제작 시작")·보류 해제·run 발급·감사 + ``PRODUCTION_STARTED`` OrderEvent 직접
        add. mutation_version +1, ``order.status`` 무변경. 응답에 ``run_started: True``.
        current run 이 이미 있으면 409 INVALID_STAGE("이미 제작 중인 주문이에요.").
    (b) CONFIRM(호환 — 승인이 단계를 못 넘긴 옛 주문) — 기존 그대로 CONFIRM quest 게이트 뒤
        ``transition_order(PRODUCTION_START, CONFIRM→PRODUCTION)`` + 같은 side-effect.
    (c) 그 밖 — 409 INVALID_STAGE("제작 대기일 때만 제작을 시작할 수 있어요.").

    공통 게이트 순서: 존재(404) → team 권한(데코레이터 403) → 단계(409) → 보류(HOLD_ACTIVE
    409, release_hold 예외) → [(b) 만] CONFIRM quest 완료(QUEST_INCOMPLETE 409 — CONFIRM quest
    없음도 409, reason QUEST_MISSING; 2026-09-20 F2). same-key
    (idempotency) 재요청은 두 경로 모두 저장된 성공을 replay 한다(side-effect 없음).
    """
    db = get_db()
    try:
        # 첫 조회부터 행 잠금 — 보류·퀘스트·도면 게이트를 모두 잠금 아래 sd 로 판정한다(2a-2).
        order = lock_order_row(db, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        release_hold = body.get("release_hold") is True
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_start", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []

        sd = _ensure_dict(order.structured_data)
        hold_was_active = _hold_active(sd)[0]
        stage = order.erp_stage_code
        from_stage = read_main_stage(order)
        run_only_path = stage in ("생산", "PRODUCTION")

        # replay(같은 key 저장 receipt 존재) 가 아니면 전제 게이트를 검사한다.
        if not _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_START, idem_key):
            if run_only_path:
                # 중복 run 발급은 권한 문제가 아니라 잘못된 데이터다 — 관리자도 못 뚫는다.
                if _current_production_run(db, order_id) is not None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "이미 제작 중인 주문이에요."}), 409
                blocked = _punch_or_return(
                    _hold_block_response(sd, release_hold), "HOLD_ACTIVE", override, punched)
                if blocked is not None:
                    return blocked
                # Q2(2a-2): 제작 대기인데 도면 수정 중(RETURNED·TRANSFERRED)이면 막는다.
                blocked = _punch_or_return(
                    _drawing_block_response(db, order, sd, revision_in_flight_block),
                    "DRAWING_STATUS", override, punched)
                if blocked is not None:
                    return blocked
            elif stage in ("고객컨펌", "CONFIRM"):
                blocked = _punch_or_return(
                    _hold_block_response(sd, release_hold), "HOLD_ACTIVE", override, punched)
                if blocked is not None:
                    return blocked
                blocked = _punch_or_return(
                    _stage_quest_block(sd, "CONFIRM", "고객컨펌", require_quest=True),
                    "QUEST_INCOMPLETE", override, punched)
                if blocked is not None:
                    return blocked
                # C21(2a-2): 고객컨펌 → 생산은 도면 고객컨펌 완료(CONFIRMED)일 때만(허용 목록).
                blocked = _punch_or_return(
                    _drawing_block_response(db, order, sd, confirm_exit_block),
                    "DRAWING_STATUS", override, punched)
                if blocked is not None:
                    return blocked
                # 확정 뒤 최종 도면을 다 올려야 넘긴다(2026-12-15 — 넘기기 승인과 같은 게이트, 알림은 없다).
                blocked = _punch_or_return(
                    _final_drawing_block_response(order, sd), "FINAL_DRAWING_PENDING", override, punched)
                if blocked is not None:
                    return blocked
            elif override is None:
                return jsonify({"success": False, "code": "INVALID_STAGE",
                                "message": "제작 대기일 때만 제작을 시작할 수 있어요."}), 409
            else:
                # 단계 전제를 뚫었으면 고객컨펌 호환 경로와 같은 게이트를 돌되 함께 건너뛴다.
                punched.append("INVALID_STAGE")
                _punch_or_return(
                    _hold_block_response(sd, release_hold), "HOLD_ACTIVE", override, punched)
                _punch_or_return(
                    _stage_quest_block(sd, "CONFIRM", "고객컨펌", require_quest=True),
                    "QUEST_INCOMPLETE", override, punched)
                _punch_or_return(
                    _drawing_block_response(db, order, sd, confirm_exit_block),
                    "DRAWING_STATUS", override, punched)
                _punch_or_return(
                    _final_drawing_block_response(order, sd), "FINAL_DRAWING_PENDING", override, punched)

        if run_only_path:
            # (a) 단계 무변경 — run 발급만 mutation 으로 감싼다(row lock·version++·receipt).
            def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
                target = orders[0]
                _apply_start_side_effects(sess, target, user, user_id, release_hold, hold_was_active)
                sess.add(started_event(order_id, user_id))
                return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

            try:
                execute_order_mutation(
                    db, actor_user_id=user_id, policy_id=_POLICY_PRODUCTION_START,
                    order_ids=[order_id], scope_hash=_scope_hash("PRODUCTION_START", order_id),
                    request_hash=_request_hash(body), idempotency_key=idem_key,
                    mutation=_mutate,
                )
            except RevisionError as exc:
                db.rollback()
                return _transition_error_response(exc)
            if override is not None and punched:
                record_admin_override_event(
                    db, order, override=override, gates=punched,
                    route="erp_orders_production.api_production_start", axis="MAIN",
                    from_value="", to_value="")
            db.commit()
            floor_alarm.flush(db)
            return jsonify({"success": True, "message": "제작이 시작됐어요.",
                            "new_status": "PRODUCTION", "run_started": True})

        # (b) CONFIRM 호환 경로 — 엔진 전이 CONFIRM→PRODUCTION + same-tx side-effect.
        try:
            result = transition_order(
                db, command_id="PRODUCTION_START", order_id=order_id,
                actor_user_id=user_id, expected_from=from_stage, target_value="PRODUCTION",
                scope_hash=_scope_hash("PRODUCTION_START", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                emergency_override=bool(override),
                reason=(override.reason if override is not None else None),
                drawing_gate_waived=("DRAWING_STATUS" in punched or "FINAL_DRAWING_PENDING" in punched),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        if not result.replayed:
            _apply_start_side_effects(db, order, user, user_id, release_hold, hold_was_active)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_start", axis="MAIN",
                from_value=from_stage, to_value="PRODUCTION")
        db.commit()
        floor_alarm.flush(db)
        return jsonify({"success": True, "message": "제작이 시작됐어요.", "new_status": "PRODUCTION"})
    except Exception as exc:  # noqa: BLE001 - 최종 방어(구체 전이 예외는 위에서 매핑)
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500
