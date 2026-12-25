"""시공 시작과 시공 완료의 주소."""

import copy
import uuid
from typing import Any

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.api.construction import item_done as _item_done
from foms.areas.construction_work.queries.attempts import _current_attempt
from foms.areas.construction_work.schemas.policy import (
    COMPLETE_SUCCESS_MESSAGE,
    _CONSTRUCTION_STAGES,
    _POLICY_CONSTRUCTION_COMPLETE,
    _POLICY_CONSTRUCTION_START,
)
from foms.areas.construction_work.service.requests import (
    _apply_complete_side_effects,
    _audit_construction,
    _evidence_gate_missing,
    _fresh_evidence,
    _idempotency_key,
    _request_hash,
    _scheduled_date,
    _scope_hash,
    _transition_error_response,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.construction import undo as undo_log
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.feature_flags import env_bool
from foms.services.notifications.installer_notices import done_installer_names, notify_construction_done
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.construction_finish_service import finish_gate_code, finish_gate_response
from foms.services.orders.construction_visit import split_flow_active, split_production_start_allowed
from foms.services.orders.gate_helpers import idempotency_receipt_exists as _idempotency_receipt_exists
from foms.services.orders.order_transition_service import TransitionError, transition_order
from foms.services.orders.remake_service import close_on_complete as close_remake_on_complete
from foms.services.orders.remake_state import REMAKE_GATE_CODE, complete_gate_message as remake_complete_gate
from foms.services.orders.revision import RevisionError, execute_order_mutation
from foms.services.orders.state_axes import read_main_stage
from foms.services.partners.notify import notify_partner_construction_done
from foms.web.auth import get_user_by_id
from models import Order, OrderConstructionAttempt, OrderEvent


@login_required
@erp_construction_edit_required
def api_construction_start(order_id):
    """시공 시작 — 새 UUID attempt(IN_PROGRESS·is_current) 발급 + evidence 격리.

    시공중(CONSTRUCTION) 단계이고 현재 열린 attempt 가 없어야 한다(있으면 409 ALREADY_STARTED
    — 새 attempt override 금지). 새 attempt 는 빈 evidence 로 발급하고 live evidence 블록도
    초기화해 이전(재작업) attempt evidence 혼입을 0으로 만든다. version/receipt/event 는 REV-00
    execute_order_mutation 이 원자 보장한다. same-key 재요청은 replay(중복 발급 0).
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if (
            not order
            or getattr(order, "status", None) == "DELETED"
            or getattr(order, "deleted_at", None) is not None
        ):
            return jsonify({"success": False, "message": "Order not found"}), 404

        body = request.get_json(silent=True) or {}
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_construction.api_construction_start", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []

        # 제품마다 '시공 끝'(N3): 나눠 시공하는 주문은 생산 단계에서도 먼저 시공하는 제품의 방문을 연다(단계 그대로).
        production_visit = split_production_start_allowed(order)
        if not _idempotency_receipt_exists(db, user_id, _POLICY_CONSTRUCTION_START, idem_key):
            if order.erp_stage_code not in _CONSTRUCTION_STAGES and not production_visit:
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "시공 대기 상태에서만 시공을 시작할 수 있습니다."}), 409
                punched.append("INVALID_STAGE")
            # 중복 attempt 발급은 권한 문제가 아니라 잘못된 데이터다 — 관리자도 못 뚫는다.
            if _current_attempt(db, order_id) is not None:
                return jsonify({"success": False, "code": "ALREADY_STARTED",
                                "message": "이미 진행 중인 시공 attempt 가 있습니다."}), 409

        captured: dict[str, Any] = {}

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            o = orders[0]
            before = undo_log.capture(sess, o)
            now = now_utc_naive()
            sd = copy.deepcopy(_ensure_dict(o.structured_data))
            # 이전 attempt evidence 격리: live 블록을 새 attempt 기준으로 초기화.
            construction = sd.get("construction")
            if not isinstance(construction, dict):
                construction = {}
                sd["construction"] = construction
            construction["evidence"] = undo_log.start_evidence(construction, _fresh_evidence())
            wf = sd.get("workflow") or {}
            hist = wf.get("history") or []
            hist.append({"stage": "PRODUCTION" if production_visit else "CONSTRUCTION",
                         "updated_at": now.isoformat(),
                         "updated_by": user.name if user else "Unknown", "note": "시공 시작"})
            wf["history"] = hist
            sd["workflow"] = wf
            o.structured_data = sd
            flag_modified(o, "structured_data")

            attempt = OrderConstructionAttempt(
                id=str(uuid.uuid4()), order_id=o.id, status="IN_PROGRESS", is_current=True,
                evidence=_fresh_evidence(), started_at=now,
                started_by=user.name if user else None, scheduled_date=_scheduled_date(sd),
            )
            sess.add(attempt)
            sess.add(OrderEvent(
                order_id=o.id, event_type="CONSTRUCTION_STARTED",
                payload={"attempt_id": attempt.id, "domain": "CONSTRUCTION_DOMAIN",
                         "action": "CONSTRUCTION_STARTED"},
                created_by_user_id=user_id,
            ))
            undo_log.record(sess, o, before, action=undo_log.START, user_id=user_id, attempt_id=attempt.id)
            captured["attempt_id"] = attempt.id
            return {o.id: []}

        try:
            execute_order_mutation(
                db, actor_user_id=user_id, policy_id=_POLICY_CONSTRUCTION_START,
                order_ids=[order_id], scope_hash=_scope_hash("CONSTRUCTION_START", order_id),
                request_hash=_request_hash(body), mutation=_mutate, idempotency_key=idem_key,
            )
        except RevisionError as exc:
            db.rollback()
            return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code

        _audit_construction(order, "CONSTRUCTION_STARTED", user_id)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_construction.api_construction_start", axis="CONSTRUCTION",
                from_value="", to_value="")
        db.commit()
        return jsonify({"success": True, "message": "시공이 시작되었습니다.",
                        "attempt_id": captured.get("attempt_id")})
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500


@login_required
@erp_construction_edit_required
def api_construction_complete(order_id):
    """시공 완료 — main CONSTRUCTION→COMPLETED + 현재 attempt 를 COMPLETED 로 닫는다.

    시공중 stage 에서만 완료할 수 있다. CS 단계 · CS 승인은 거치지 않고(2026-12-14 사장님 결정) 보류 · 열린 AS 만
    막는다(409 ``HOLD_ACTIVE`` · ``AS_ACTIVE`` — 관리자는 뚫을 수 있다). live evidence(after≥2·signature) 요건은
    **기본 on** 이다 — 끄려면 ``FOMS_CONSTRUCTION_GATE_ENABLED`` 를 명시적으로 false 로 둔다. 전이는 STATE-CORE
    transition_order 로 원자 실행하고, 전이 후 same-tx 로 증빙 봉인 · 차수 닫기 · history · 감사를 남긴다.
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if not order or getattr(order, "status", None) == "DELETED" or getattr(order, "deleted_at", None) is not None:
            return jsonify({"success": False, "message": "Order not found"}), 404

        # 본문 파싱이 증빙 게이트보다 먼저다 — 관리자가 그 게이트를 뚫으려면 본문의
        # ``admin_override`` 를 먼저 읽어야 한다.
        body = request.get_json(silent=True) or {}
        completion_note = (body.get("completion_note") or "").strip()
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_construction.api_construction_complete", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []
        from_stage = read_main_stage(order)

        # 재시공이 열려 있으면 재방문 날짜 · 시공자가 잡혀 있어야 완료된다(관리자도 못 뚫는다 — 설계서 2026-12-16 §5).
        gate_msg = remake_complete_gate(order.structured_data, get_today_kst().isoformat())
        if gate_msg:
            return jsonify({"success": False, "data": None, "code": REMAKE_GATE_CODE,
                            "message": gate_msg, "error": gate_msg}), 409

        # 제품마다 '시공 끝'(설계서 5.3): 스위치가 켜진 나눠 시공 주문은 "오늘 끝낸 제품"(done_item_uids)으로
        # 부분 방문 / 완료를 가른다. 아니면 이 값은 무시하고 아래 지금 흐름 그대로다.
        if split_flow_active(order.structured_data):
            return _item_done.split_complete_response(
                db, order_id, body=body, user=user, user_id=user_id, override=override)

        if env_bool("FOMS_CONSTRUCTION_GATE_ENABLED", default=True):
            missing = _evidence_gate_missing(order)
            if missing:
                if override is None:
                    return (
                        jsonify({"success": False, "error": "완료 요건 미충족",
                                 "message": "완료 요건 미충족", "data": {"missing": missing}}),
                        400,
                    )
                punched.append("EVIDENCE_MISSING")

        if not _idempotency_receipt_exists(db, user_id, _POLICY_CONSTRUCTION_COMPLETE, idem_key):
            if order.erp_stage_code not in _CONSTRUCTION_STAGES:
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "시공중 상태에서만 시공을 완료할 수 있습니다."}), 409
                punched.append("INVALID_STAGE")
            gate = finish_gate_code(order)
            if gate is not None:
                if override is None:
                    return finish_gate_response(gate)
                punched.append(gate)

        before = undo_log.capture(db, order)
        try:
            result = transition_order(
                db, command_id="CONSTRUCTION_COMPLETE", order_id=order_id,
                actor_user_id=user_id, expected_from=from_stage, target_value="COMPLETED",
                scope_hash=_scope_hash("CONSTRUCTION_COMPLETE", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                emergency_override=bool(override),
                reason=(override.reason if override is not None else None),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        if not result.replayed:
            _apply_complete_side_effects(db, order, user, user_id, completion_note)
            close_remake_on_complete(order, actor_user_id=user_id)
            undo_log.record(db, order, before, action=undo_log.COMPLETE, user_id=user_id)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_construction.api_construction_complete", axis="MAIN",
                from_value=from_stage, to_value="COMPLETED")
        db.commit()
        notify_partner_construction_done(db, order)  # PARTNER-FOMS 6-2: 협력사 주문이면 협력사 직원 웹 푸시
        if not result.replayed:  # 기사님이 누른 시공 완료 — 출고 · CS · 회계 · 그 주문 영업 담당(설계서 2026-12-17 §3)
            notify_construction_done(db, order, done_installer_names(order, user), actor_user_id=user_id)
        return jsonify({"success": True, "message": COMPLETE_SUCCESS_MESSAGE,
                        "new_status": "COMPLETED", "data": {"new_status": "COMPLETED"}, "error": None})
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_start": api_construction_start,
    "erp_orders_construction.api_construction_complete": api_construction_complete,
}
