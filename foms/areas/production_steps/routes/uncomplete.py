"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from flask import jsonify, request, session

from foms.areas.production_base.service.order_write_helpers import (
    _replay_from,
    _request_hash,
    _scope_hash,
    _transition_error_response,
)
from foms.areas.production_base.service.part_access import UNCOMPLETE_LEAD_ONLY_MESSAGE
from foms.areas.production_base.service.rework_sheets import ReworkRefusal
from foms.areas.production_base.service.uncomplete_pick import (
    read_uncomplete_pick,
    wants_pick,
)
from foms.areas.production_steps.routes.orders_gates import (
    _idempotency_key,
    _production_steps_edit_required,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_UNCOMPLETE
from foms.areas.production_steps.service.order_changes import _apply_uncomplete_side_effects
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.gate_helpers import (
    idempotency_receipt_exists as _idempotency_receipt_exists,
)
from foms.services.orders.order_transition_service import (
    TransitionError,
    transition_order,
)
from foms.services.orders.revision import RevisionError
from foms.services.orders.state_axes import read_main_stage
from models import Order


@login_required
@_production_steps_edit_required
@lead_or_admin_required(UNCOMPLETE_LEAD_ONLY_MESSAGE)
def api_production_uncomplete(order_id: int):
    """완료 취소 (제작완료 → 제작중/PRODUCTION 되돌림), transition_order(PRODUCTION_UNCOMPLETE) 경유.

    제작완료(시공/CONSTRUCTION) 상태의 주문을 다시 제작중(PRODUCTION)으로 되돌린다.
    후진 전이이므로 **보류 게이트를 적용하지 않는다**(cancel 참조 — 보류는 유지된다).
    가드는 404 → INVALID_STAGE(제작완료가 아니면 409) 순서. 상태 변이는 canonical 엔진
    경유이며, 전이 후 same-tx 로 history·재제작 복원·run 재개(마지막 COMPLETED run 을 current
    로, 없으면 신규 발급 — 버킷 = 단계 + run)·SecurityLog 를 반영한다.

    **재제작 복원**: 직전 완료가 재제작 완료였다면(``rework`` dict 에 ``completed_at`` 가 있고
    ``active`` 가 False) 완료를 되돌리며 rework 를 ``active=True`` 로 복원하고 ``completed_at``
    키를 제거한다(회차 count 는 불변). 재제작 완료가 아니었으면 rework 는 건드리지 않는다.

    :param order_id: 대상 주문 id.
    :return: ``{success, message, new_status}`` 또는 오류 JSON(에러 키 = message).
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_uncomplete", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []
        from_stage = read_main_stage(order)
        pick = None
        if wants_pick(body):  # 고른 도면만(사장님 2026-12-10) — 잘못 고른 것은 업무 문이 아니라 잘못된 요청(관리자 뚫기 없음)
            try:
                pick = read_uncomplete_pick(user, order.structured_data, body)
            except ReworkRefusal as refusal:
                return jsonify(refusal.body()), refusal.status

        # 전이 전제조건: 제작완료(시공/CONSTRUCTION) 에서만 완료 취소 허용. 레거시 한글 값 포함.
        if not (replay := _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_UNCOMPLETE, idem_key)):
            if order.erp_stage_code not in ("시공", "CONSTRUCTION"):
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "제작 완료일 때만 완료 취소할 수 있어요."}), 409
                punched.append("INVALID_STAGE")

        try:
            result = transition_order(
                db, command_id="PRODUCTION_UNCOMPLETE", order_id=order_id,
                # 하드코딩 문자열 대신 **요청 직전에 읽은 실제 축 값**을 넘긴다(계약 C5) — 같은 키 다시 보내기만 출발 단계(답 78 replay).
                # 잠금 아래 expected_from 재확인은 그대로 돌아야 동시 편집을 덮지 않는다.
                actor_user_id=user_id, expected_from=_replay_from("PRODUCTION_UNCOMPLETE", from_stage, replay), target_value="PRODUCTION",
                scope_hash=_scope_hash("PRODUCTION_UNCOMPLETE", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                emergency_override=bool(override),
                reason=(override.reason if override is not None else None),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        if not result.replayed:
            _apply_uncomplete_side_effects(db, order, user, user_id, result.event_id, body.get("factories"), pick)
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_uncomplete", axis="MAIN",
                from_value=from_stage, to_value="PRODUCTION")
        db.commit()
        return jsonify({
            "success": True,
            "message": (f"도면 {len(pick.entries)}장의 완료를 취소했어요. 검수만 다시 해요." if pick is not None
                        else "완료를 취소했어요. (제작 중 복귀)"),
            "new_status": "PRODUCTION",
        })
    except Exception as exc:  # noqa: BLE001 - 최종 방어(구체 전이 예외는 위에서 매핑)
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500
