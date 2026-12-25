"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from typing import Any

from flask import jsonify, request, session

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.order_write_helpers import (
    _current_production_run,
    _request_hash,
    _scope_hash,
    _supersede_production_run,
    _transition_error_response,
)
from foms.areas.production_base.service.part_access import CANCEL_LEAD_ONLY_MESSAGE
from foms.areas.production_steps.routes.orders_gates import (
    _idempotency_key,
    _production_steps_edit_required,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_CANCEL
from foms.areas.production_steps.service.order_changes import _apply_cancel_side_effects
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
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order


@login_required
@_production_steps_edit_required
@lead_or_admin_required(CANCEL_LEAD_ONLY_MESSAGE)
def api_production_cancel(order_id: int):
    """제작 취소 (제작중 → 제작대기 복귀) — 단계는 PRODUCTION 그대로, current run 만 닫는다.

    제작 취소 ≠ 컨펌 취소(2026-09-17). 단계 축은 움직이지 않고 current run 을 SUPERSEDED·
    ``is_current=False`` 로 종결하면 보드 버킷(단계 + run)이 제작대기로 돌아간다. 후진이므로
    **보류 게이트를 적용하지 않는다** — 보류는 전진(시작·완료·수정 제작)만 막는 배지이며,
    되돌리기는 보류가 걸린 채로도 허용한다(단, 아래처럼 정리한다). 가드는 404 →
    INVALID_STAGE(제작중이 아니면 409) → INVALID_STAGE(current run 없으면 409, "제작 시작 전
    주문은 취소할 수 없어요.") 순서. transition_order 를 타지 않고
    ``execute_order_mutation``(REV-00) 으로 감싸 row lock·mutation_version++·idempotency
    receipt 를 보장하며, ``PRODUCTION_CANCELLED`` OrderEvent 는 직접 add 한다(단계 축이
    안 움직이므로 STAGE_NOTIFICATION 오발송 없음). 응답 ``new_status`` 는 "PRODUCTION".

    **깨끗한 되돌림(F-1)**: 취소는 진행 자체를 되돌리므로 진행 플래그를 정리한다(이력 보존).
    ``sd['production']`` 이 dict 면 (1) ``rework`` dict 의 ``active`` 를 False 로(count·reason·at
    보존), (2) ``hold`` 가 active 면 이력에 보존한 뒤 hold 초기화(정본 보류 축 ``workflow.hold`` · 상태도 같이 — 사장님 답 76).
    이렇게 하면 제작대기로 복귀한 카드/시트에 재제작·보류 배지가 잔존하지 않는다.
    (완료 취소 ``uncomplete`` 는 제작중 복귀라 rework 를 **복원**하므로 여기와 반대다.)

    :param order_id: 대상 주문 id.
    :param reason: (body) 취소 사유(선택, trim). 빈 값 허용.
    :return: ``{success, message, new_status}`` 또는 오류 JSON(에러 키 = message).
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        reason_raw = body.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_cancel", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []

        # replay(같은 key 저장 receipt 존재) 가 아니면 전제 게이트를 검사한다.
        # 전제조건: 제작중(생산/PRODUCTION + current run) 에서만 취소 허용. 레거시 한글 값 포함.
        if not _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_CANCEL, idem_key):
            if order.erp_stage_code not in ("생산", "PRODUCTION"):
                if override is None:
                    return jsonify({"success": False, "code": "INVALID_STAGE",
                                    "message": "제작 중일 때만 제작 시작을 취소할 수 있어요."}), 409
                punched.append("INVALID_STAGE")
            if _current_production_run(db, order_id) is None:
                # 닫을 run 이 없는 것은 권한 문제가 아니라 없는 일을 되돌리라는 요청이다 —
                # 관리자도 못 뚫는다(중복 발급 계열과 같은 축).
                return jsonify({"success": False, "code": "INVALID_STAGE",
                                "message": "제작 시작 전 주문은 취소할 수 없어요."}), 409

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            target = orders[0]
            run_id = _supersede_production_run(_current_production_run(sess, order_id))  # 회차 닫기 한 곳(도면 길과 같이 씀)
            _apply_cancel_side_effects(sess, target, user, user_id, reason, run_id)
            return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

        try:
            execute_order_mutation(
                db, actor_user_id=user_id, policy_id=_POLICY_PRODUCTION_CANCEL,
                order_ids=[order_id], scope_hash=_scope_hash("PRODUCTION_CANCEL", order_id),
                request_hash=_request_hash(body), idempotency_key=idem_key,
                mutation=_mutate,
            )
        except RevisionError as exc:
            db.rollback()
            return _transition_error_response(exc)
        if override is not None and punched:
            # 취소는 단계 축을 움직이지 않는다(run 만 닫는다) — from/to 는 빈 문자열이다.
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_cancel", axis="MAIN",
                from_value="", to_value="")
        db.commit()
        floor_alarm.flush(db)
        return jsonify({
            "success": True,
            "message": "제작을 취소했어요. (제작 대기 복귀)",
            "new_status": "PRODUCTION",
        })
    except Exception as exc:  # noqa: BLE001 - 최종 방어(구체 전이 예외는 위에서 매핑)
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500
