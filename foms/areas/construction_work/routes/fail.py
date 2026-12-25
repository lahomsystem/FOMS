"""시공 불가의 주소."""

from flask import jsonify, request, session

from foms.areas.construction_work.routes.common import answer, read_idempotency_key
from foms.areas.construction_work.schemas.policy import REWORK_LABELS, REWORK_STAGE_MAP
from foms.areas.construction_work.service import visit_fail as _visit_fail
from foms.areas.construction_work.service.fail import _apply_fail_side_effects
from foms.areas.construction_work.service.requests import (
    audit_construction,
    request_hash,
    scope_hash,
    transition_error,
)
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.construction import undo as undo_log
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.orders.order_transition_service import TransitionError, transition_order
from foms.services.orders.remake_state import remake_block_body
from foms.services.orders.revision import RevisionError
from models import Order


@login_required
@erp_construction_edit_required
def api_construction_fail(order_id):
    """시공 불가(재작업) — 현재 attempt REWORKED 봉인 + 사유별 이전 단계 되돌림.

    현재 attempt 를 ``REWORKED``(``is_current=False``·terminal)로 봉인하고 live evidence 를 그
    attempt 스냅샷으로 남긴다. 과거 attempt 는 immutable(is_current attempt 만 write 대상)이므로
    재작업은 override 가 아니라 다음 시공 시작이 **새 attempt 를 append** 한다. main stage 는 사유
    (drawing/measurement/product/site)별 이전 단계로 되돌리며, 그 전이는 STATE-CORE
    :func:`transition_order` 한 경로만 탄다(``execute_order_mutation`` 중첩 금지 — 이중 영수증·
    이중 버전 방지). 시공중이 아니면 엔진이 단계 충돌 409(``INVALID_STAGE``)를 돌려준다.
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if (
            not order
            or getattr(order, "status", None) == "DELETED"
            or getattr(order, "deleted_at", None) is not None
        ):
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

        data = request.get_json() or {}
        reason = data.get("reason", "site_issue")
        detail = data.get("detail", "")
        reschedule_date = data.get("reschedule_date")
        idem_key = read_idempotency_key(data)
        new_stage = REWORK_STAGE_MAP.get(reason, "CONSTRUCTION")

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        reason_label = REWORK_LABELS.get(reason, reason)
        # 사유 상세는 전이 이벤트 payload 의 reason 에 함께 싣는다 — 타임라인에서
        # "무엇 때문에 되돌렸는가" 를 이벤트 하나만 보고 알 수 있어야 한다.
        transition_reason = f"{reason_label}: {detail}" if detail else reason_label

        blocked = remake_block_body(order, "fail")   # 재시공이 열린 주문은 단계를 되돌리지 않는다
        if blocked is not None:
            return jsonify(blocked), 409

        # 제품마다 '시공 끝': 나눠 시공 주문의 생산 단계 방문은 방문만 닫는다(단계 · 상태 그대로, 사유별 되돌림 없음).
        if _visit_fail.production_visit_fail_applies(db, order, user_id, idem_key):
            return _visit_fail.visit_fail_response(
                db, order_id, data=data, user=user, user_id=user_id, reason=reason, detail=detail,
                reschedule_date=reschedule_date, idem_key=idem_key)

        before = undo_log.capture(db, order)
        try:
            result = transition_order(
                db, command_id="CONSTRUCTION_REWORK", order_id=order_id,
                actor_user_id=user_id, expected_from="CONSTRUCTION", target_value=new_stage,
                scope_hash=scope_hash("CONSTRUCTION_REWORK", order_id),
                request_hash=request_hash(data), idempotency_key=idem_key,
                reason=transition_reason, source_screen="erp_construction_dashboard",
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return answer(transition_error(exc))

        # 단계·status 는 전이가 소유한다 — 부수효과는 전이 뒤 같은 tx 에서만.
        # replay(같은 Idempotency-Key 재전송)면 전이가 아무것도 다시 쓰지 않으므로
        # 이력·attempt 봉인도 다시 남기지 않는다(시공 완료·CS 완료와 같은 모양).
        if not result.replayed:
            attempt_id = _apply_fail_side_effects(
                db, order, user, user_id, reason, detail, reschedule_date)
            undo_log.record(db, order, before, action=undo_log.FAIL, user_id=user_id)
            audit_construction(
                order, "CONSTRUCTION_REWORK_REQUESTED", user_id,
                note=reason_label,
                extra={"reason": reason, "detail": detail or None, "new_stage": new_stage,
                       "attempt_id": attempt_id},
            )
        db.commit()
        return jsonify({
            "success": True,
            "message": f"시공 불가로 처리되었습니다. {reason_label}로 인해 {new_stage} 단계로 이동합니다.",
            "new_status": new_stage,
            "reason": reason,
        })
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_fail": api_construction_fail,
}
