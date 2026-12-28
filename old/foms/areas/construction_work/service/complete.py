"""시공 완료. 주문을 완료 단계로 옮기고 열린 방문 기록을 닫는다."""

from typing import Any, Optional

from foms.areas.construction_work.queries.attempts import receipt_exists
from foms.areas.construction_work.schemas.policy import (
    COMPLETE_ROUTE,
    COMPLETE_SUCCESS_MESSAGE,
    CONSTRUCTION_STAGES,
    POLICY_COMPLETE,
)
from foms.areas.construction_work.service import undo as undo_log
from foms.areas.construction_work.service.requests import (
    Reply,
    WorkRequest,
    apply_complete_side_effects,
    evidence_gate_missing,
    record_override,
    request_hash,
    scope_hash,
    transition_error,
)
from foms.core.clock import get_today_kst
from foms.core.order_doc import RevisionError
from foms.services.feature_flags import env_bool
from foms.services.notifications.installer_notices import done_installer_names, notify_construction_done
from foms.services.orders.construction_finish_service import FINISH_GATE_MESSAGES, finish_gate_code
from foms.services.orders.gate_helpers import punch_or_return
from foms.services.orders.order_transition_service import TransitionError, TransitionResult, transition_order
from foms.services.orders.remake_service import close_on_complete
from foms.services.orders.remake_state import REMAKE_GATE_CODE, complete_gate_message
from foms.services.orders.state_axes import read_main_stage
from foms.services.partners.notify import notify_partner_construction_done
from models import Order


def remake_refusal(order: Order) -> Optional[Reply]:
    """재시공이 열렸는데 다시 갈 날과 시공자가 안 잡혔으면 거절하는 답. 관리자도 건너뛰지 못한다."""
    message = complete_gate_message(order.structured_data, get_today_kst().isoformat())
    if not message:
        return None
    return {"success": False, "data": None, "code": REMAKE_GATE_CODE, "message": message, "error": message}, 409


def complete_construction(db: Any, order: Order, work: WorkRequest, completion_note: str) -> Reply:
    """주문을 완료로 옮겨 저장하고 알린다. 같은 요청이 다시 오면 저장도 직원 알림도 되풀이하지 않는다."""
    from_stage = read_main_stage(order)
    punched: list[str] = []
    refusal = _refusal(db, order, work, punched)
    if refusal is not None:
        return refusal

    before = undo_log.capture(db, order)
    try:
        result = move_to_completed(db, order, work, from_stage)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error(exc)

    if not result.replayed:
        apply_complete_side_effects(db, order, work.user, work.user_id, completion_note)
        close_on_complete(order, actor_user_id=work.user_id)
        undo_log.record(db, order, before, action=undo_log.COMPLETE, user_id=work.user_id)
    record_override(db, order, work, punched, route=COMPLETE_ROUTE, axis="MAIN",
                    from_value=from_stage, to_value="COMPLETED")
    db.commit()
    notify_partner_construction_done(db, order)
    if not result.replayed:
        notify_construction_done(db, order, done_installer_names(order, work.user), actor_user_id=work.user_id)
    return {"success": True, "message": COMPLETE_SUCCESS_MESSAGE, "new_status": "COMPLETED",
            "data": {"new_status": "COMPLETED"}, "error": None}, 200


def _refusal(db: Any, order: Order, work: WorkRequest, punched: list[str]) -> Optional[Reply]:
    """지금 완료할 수 없으면 거절하는 답. 관리자가 건너뛴 검사는 `punched` 에 적는다."""
    # 사진 · 서명은 다시 보낸 요청에서도 본다. 단계는 앞 요청이 이미 옮겼으니 처음 온 요청에서만 본다.
    refusal = punch_or_return(evidence_refusal(order), "EVIDENCE_MISSING", work.override, punched)
    if refusal is not None or receipt_exists(db, work.user_id, POLICY_COMPLETE, work.idem_key):
        return refusal
    refusal = punch_or_return(stage_refusal(order), "INVALID_STAGE", work.override, punched)
    if refusal is not None:
        return refusal
    return finish_refusal(order, work, punched)


def finish_refusal(order: Order, work: WorkRequest, punched: list[str]) -> Optional[Reply]:
    """보류 중이거나 AS 가 열려 있으면 완료를 거절하는 답. 관리자가 건너뛰면 `punched` 에 적고 넘긴다."""
    code = finish_gate_code(order)
    if code is None:
        return None
    message = FINISH_GATE_MESSAGES[code]
    held = {"success": False, "code": code, "message": message, "error": message}, 409
    return punch_or_return(held, code, work.override, punched)


def evidence_refusal(order: Order) -> Optional[Reply]:
    """시공 뒤 사진 두 장과 서명이 모자라면 거절하는 답. 환경변수로 끌 수 있다."""
    missing = evidence_gate_missing(order) if env_bool("FOMS_CONSTRUCTION_GATE_ENABLED", default=True) else []
    if not missing:
        return None
    return {"success": False, "error": "완료 요건 미충족", "message": "완료 요건 미충족",
            "data": {"missing": missing}}, 400


def stage_refusal(order: Order) -> Optional[Reply]:
    """시공 단계가 아니면 거절하는 답."""
    if order.erp_stage_code in CONSTRUCTION_STAGES:
        return None
    return {"success": False, "code": "INVALID_STAGE",
            "message": "시공중 상태에서만 시공을 완료할 수 있습니다."}, 409


def move_to_completed(db: Any, order: Order, work: WorkRequest, from_stage: Optional[str]) -> TransitionResult:
    """주문 단계를 완료로 옮긴다. 저장(commit)은 부른 쪽이 한다."""
    override = work.override
    return transition_order(
        db, command_id="CONSTRUCTION_COMPLETE", order_id=order.id, actor_user_id=work.user_id,
        expected_from=from_stage, target_value="COMPLETED",
        scope_hash=scope_hash("CONSTRUCTION_COMPLETE", order.id), request_hash=request_hash(work.body),
        idempotency_key=work.idem_key, emergency_override=bool(override),
        reason=override.reason if override is not None else None)
