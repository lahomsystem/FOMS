"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from flask import jsonify, request, session

from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
    _transition_error_response,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.routes.orders_gates import _idempotency_key
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.order_transition_service import TransitionError, transition_order
from foms.services.orders.revision import RevisionError
from foms.services.orders.state_axes import read_logistics
from foms.web.auth import get_user_by_id
from models import Order


@login_required
def api_set_logistics_status(order_id: int):
    """물류 상태 전이 — canonical SET_LOGISTICS_STATUS(STATE-OVERLAY-01).

    body ``{status, idempotency_key(optional)}``. ``shipment.logistics_status`` overlay 축을
    :func:`transition_order` 로 전이한다(enum NONE|MEASURED|REGIONAL_MEASURED|SCHEDULED|
    SHIPPED_PENDING). overlay 라 **main stage 불변**이며 mutation_version++·idempotency receipt·
    legacy ``OrderEvent``(LOGISTICS_STATUS_CHANGED)·같은 tx outbox(LOGISTICS_NOTIFICATION)를
    원자 기록한다. 현재 값을 expected-from 으로 읽어 낙관적으로 전이한다(동시 변경 시 409).

    권한은 출고/물류 팀(SHIPMENT_EDIT: ADMIN/MANAGER 또는 STAFF+CS/SALES/SHIPMENT)을 policy
    SSOT 로 인라인 판정한다(TESTING 에서도 강제). generic status write 는 이 엔드포인트가 아니라
    STATE-LEGACY-01 소관이며, 여기선 typed 물류 enum 만 받는다(enum 밖이면 전이 엔진이 거부).

    :param order_id: 대상 주문 id.
    :return: ``{success, data:{logistics_status}}`` 또는 오류 JSON.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        target = payload.get("status")
        if not isinstance(target, str) or not target.strip():
            return jsonify({"success": False, "error": "status 값이 올바르지 않아요."}), 400
        target = target.strip()

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        decision = evaluate_policy(POLICY_REGISTRY["SHIPMENT_EDIT"], user)
        if not decision.allowed:
            return jsonify({"success": False, "code": decision.code, "message": decision.reason}), decision.status

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        try:
            transition_order(
                db, command_id="SET_LOGISTICS_STATUS", order_id=order_id,
                actor_user_id=user_id,
                expected_from=read_logistics(order),
                target_value=target,
                scope_hash=_scope_hash("SET_LOGISTICS_STATUS", order_id),
                request_hash=_request_hash(payload),
                idempotency_key=_idempotency_key(payload),
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        _audit_production(order, "LOGISTICS_STATUS_CHANGED", user_id, note=target,
                          extra={"logistics_status": target})
        db.commit()
        return jsonify({"success": True, "data": {"logistics_status": target}})
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
