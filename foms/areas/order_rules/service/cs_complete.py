"""시공 뒤 완료 단계로 넘기는 규칙."""

import copy
import hashlib
import json
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.queries.gates import idempotency_receipt_exists
from foms.areas.order_rules.schemas.document import ensure_dict
from foms.areas.order_rules.service.complete_path import cs_quest_missing_teams, uses_regional_completion
from foms.areas.order_rules.service.items_construction_gate import (
    close_remaining_items as mark_remaining_items_done,
    items_gate_blocks,
    items_open_body,
)
from foms.areas.order_rules.service.mutation import IdempotencyKeyConflictError, RevisionError
from foms.areas.order_rules.service.stage_moves import MAIN_PIPELINE_CODES
from foms.areas.order_rules.service.state_axes import read_hold, read_logistics, read_main_stage
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.areas.order_rules.service.transition import transition_order
from foms.areas.order_rules.service.transition_commands import StageConflictError, TransitionError
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.orders.remake_service import close_on_forced_complete as close_remake_on_forced_complete
from foms.services.orders.remake_state import REMAKE_ACTIVE_CODE, remake_open
from foms.services.orders.state_axes import read_as_status
from foms.services.partners.schedule_request import set_construction_from_wish
from models import Order, OrderConstructionAttempt, SecurityLog

#: 완료를 막을 때의 답 — ``(본문, 상태 번호)``. 응답으로 바꾸는 일은 라우트가 한다.
Refusal = tuple[dict[str, Any], int]

POLICY_CS_COMPLETE = "STATE_CS_COMPLETE"
POLICY_REGIONAL_COMPLETE = "STATE_REGIONAL_COMPLETE"
CS_STAGES = ("CS",)

# 완료를 막을 때 보일 글. 코드 이름은 화면의 관리자 넘기기에 있는 것과 같아야 한다.
_GATE_MESSAGES = {
    "QUEST_INCOMPLETE": "CS 필수 승인이 완료되지 않아 완료할 수 없습니다.",
    "HOLD_ACTIVE": "보류 중인 주문은 완료할 수 없습니다.",
    "AS_ACTIVE": "진행 중인 AS 가 있어 완료할 수 없습니다.",
    REMAKE_ACTIVE_CODE: "재시공이 아직 끝나지 않아 완료할 수 없습니다. 재방문에서 [시공 완료]로 마무리해 주세요.",
}


def scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(receipt 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def request_hash(body: dict[str, Any]) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용)."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def cs_gate_code(order: Order, sd: dict[str, Any]) -> Optional[tuple]:
    """CS 완료를 막아야 하면 ``(코드, 더 알릴 것)``, 아니면 None.

    할 일 · 보류 · AS · 재시공 차례로 본다. 재시공은 스위치가 꺼져 있어도 끝나지 않은 건이 있으면 막는다. 관리자가
    넘기면 완료한 뒤 그 건을 닫는다.
    """
    missing = None if uses_regional_completion(order) else cs_quest_missing_teams(sd)
    if missing is not None:
        return ("QUEST_INCOMPLETE", {"missing_teams": missing})
    if read_hold(order) == "HELD" and not asks_before_moving():  # 켰으면 단계를 옮기기 앞에서 묻는다
        return ("HOLD_ACTIVE", {})
    if read_as_status(order) in ("RECEIVED", "IN_PROGRESS"):
        return ("AS_ACTIVE", {})
    if remake_open(order):
        return (REMAKE_ACTIVE_CODE, {})
    return None


def _gate_refusal(code: str, extra: dict[str, Any]) -> Refusal:
    """완료를 막은 답."""
    payload = {"success": False, "code": code, "message": _GATE_MESSAGES[code]}
    payload.update(extra)
    return payload, 409


def apply_cs_complete_side_effects(db: Any, order: Order, user: Any, user_id: Any,
                                   note: Optional[str] = None) -> None:
    """완료 전이 후 same-tx: current construction attempt COMPLETED 봉인 + history append + 감사.

    CS 완료 · 지방 완료 · 시공 끝 완료(:mod:`construction_finish`)가 같이 쓴다. ``note`` 를 주면
    진행 기록 · 감사 글로 그 글을 남기고, 없으면 지금처럼 경로에 맞는 글을 고른다.
    완료로 가는 모든 길(CS · 지방 · 시공 완료 · 시공 끝)이 이 함수를 거치므로 물류 겹도 여기서 닫는다.
    """
    close_logistics_on_complete(db, order, user_id)
    attempt = (
        db.query(OrderConstructionAttempt)
        .filter(
            OrderConstructionAttempt.order_id == order.id,
            OrderConstructionAttempt.is_current.is_(True),
        )
        .first()
    )
    if attempt is not None:
        attempt.status = "COMPLETED"
        attempt.is_current = False
        if attempt.completed_at is None:
            attempt.completed_at = now_utc_naive()
            attempt.completed_by = user.name if user else None
    sd = copy.deepcopy(ensure_dict(order.structured_data))
    wf = sd.setdefault("workflow", {})
    wf["stage_updated_by"] = user.name if user else "Unknown"
    hist = wf.get("history") or []
    if not note:
        note = "지방 주문 완료 -> 최종 완료" if uses_regional_completion(order) else "CS 완료 -> 최종 완료"
    hist.append({"stage": "COMPLETED",
                 "updated_at": wf.get("stage_updated_at") or now_utc_naive().isoformat(),
                 "updated_by": wf["stage_updated_by"], "note": note})
    wf["history"] = hist
    set_construction_from_wish(sd)  # 시공일이 빈 협력사 주문은 희망일을 시공일로 남긴다(목록 · 정산에서 빠지지 않게)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    db.add(SecurityLog(user_id=user_id, message=f"주문 #{order.id} {note}"))


def transition_error_response(exc: Exception) -> Refusal:
    """전이 엔진/REV helper 예외를 오류 답으로 매핑(stage 불일치는 INVALID_STAGE)."""
    code = "INVALID_STAGE" if isinstance(exc, StageConflictError) else getattr(exc, "error_code", "TRANSITION_ERROR")
    status = getattr(exc, "status_code", 409)
    return {"success": False, "code": code, "message": str(exc)}, status


def cs_complete_replay(db: Any, actor_user_id: Any, idem_key: Optional[str],
                       policy_id: str = POLICY_CS_COMPLETE) -> bool:
    """이 사람이 같은 열쇠로 이미 완료했는지. 했으면 조건을 다시 보지 않고 첫 답을 준다."""
    return idempotency_receipt_exists(db, actor_user_id, policy_id, idem_key)


def _completion_gate(db: Any, order: Order, actor_id: Any, idem_key: Optional[str],
                     override: Any, punched: list, regional: bool,
                     close_items: Optional[dict] = None) -> Optional[Refusal]:
    """정책별 단계·승인 및 공통 보류·AS 검사 결과를 반환한다. receipt는 엔진에서 검증한다.

    마지막 자리는 남은 제품 문지기다 — 관리자 뚫기로도 못 넘는다. ``close_items``
    (``close_remaining_items`` 인자 — 관리자 강제 변경)가 오면 다른 검사를 다 지난 뒤에만 남은 제품을
    ``admin_override`` 로 찍고 넘긴다(거부될 완료에 찍기만 남지 않게).
    """
    policy = POLICY_REGIONAL_COMPLETE if regional else POLICY_CS_COMPLETE
    if cs_complete_replay(db, actor_id, idem_key, policy):
        return None
    allowed = MAIN_PIPELINE_CODES[:-1] if regional else CS_STAGES
    if read_main_stage(order) not in allowed:
        if override is None:
            message = "진행 중인 지방 주문만 완료할 수 있습니다." if regional else "CS 상태에서만 완료할 수 있습니다."
            return {"success": False, "code": "INVALID_STAGE", "message": message}, 409
        punched.append("INVALID_STAGE")
    hit = cs_gate_code(order, ensure_dict(order.structured_data))
    if hit is not None:
        if override is None:
            return _gate_refusal(*hit)
        punched.append(hit[0])
    # 지금 단계가 이미 CS 면 쉰다(CS 에 갇히지 않게). 지방 완료(생산 → 완료)는 막는다.
    if items_gate_blocks(order.structured_data, "COMPLETED", current=read_main_stage(order)):
        if close_items is None:
            return items_open_body(order), 409
        # 찍기는 잠근 최신 행에 한다(잠그기 전 사본을 되쓰면 남의 저장을 덮는다). 전이 엔진이 같은 잠금을 잇는다.
        db.refresh(order, with_for_update=True)
        mark_remaining_items_done(order, **close_items)
    return None


def close_logistics_on_complete(db: Any, order: Order, actor_id: Any) -> None:
    """완료된 주문의 '설치예정 · 출고 대기' 물류 겹을 정식 전이로 닫는다. 호출자 트랜잭션을 공유한다.

    물류 겹이 남으면 상태 칸이 '완료' 대신 그 값으로 계산돼 완료 탭에서 빠진다.
    옛 보드 체크리스트는 상태 칸에만 SCHEDULED 를 써서 ``logistics_status`` 가 비어도 옛 글로 읽히므로, 지방이든 아니든 모든 완료에서 닫는다.
    """
    current = read_logistics(order)
    if current == "NONE":
        return
    transition_order(
        db, command_id="SET_LOGISTICS_STATUS", order_id=order.id, actor_user_id=actor_id,
        expected_from=current, target_value="NONE",
        scope_hash=scope_hash("SET_LOGISTICS_STATUS", order.id), request_hash=request_hash({}),
    )


def _validate_regional_replay(result: Any, order_id: int) -> None:
    """재전송 결과의 주문번호를 확인한다. 다른 주문이면 충돌 예외를 발생시킨다."""
    if result.replayed and not any(
        row.get("order_id") == order_id for row in result.mutation.body.get("resources", [])
    ):
        raise IdempotencyKeyConflictError("idempotency key belongs to another order.")


def _closing_items(actor_user: Any, actor_user_id: Any, reason: str, db: Any) -> dict[str, Any]:
    """남은 제품을 찍을 때 남길 사람과 사유."""
    return {"user_id": actor_user_id, "user_name": getattr(actor_user, "name", "") or "",
            "reason": reason, "db": db}


def _move_to_completed(
    db: Any, order: Order, regional: bool, from_stage: Any, *, actor_user: Any, actor_user_id: Any, body: dict[str, Any],
    idempotency_key: Optional[str], override: Any, expected_version: Optional[int],
) -> None:
    """단계를 완료로 옮기고 뒤따르는 기록을 남긴다. 같은 요청이 다시 온 것이면 기록은 남기지 않는다."""
    command_id = "REGIONAL_COMPLETE" if regional else "CS_COMPLETE"
    result = transition_order(
        db, command_id=command_id, order_id=order.id, actor_user_id=actor_user_id,
        expected_from=from_stage, target_value="COMPLETED",
        scope_hash=scope_hash(command_id, order.id),
        request_hash=request_hash({"order_id": order.id, "body": body} if regional else body),
        idempotency_key=idempotency_key,
        expected_version=expected_version,
        emergency_override=bool(override),
        reason=(override.reason if override is not None else None),
    )
    if regional:
        _validate_regional_replay(result, order.id)
    if not result.replayed:
        apply_cs_complete_side_effects(db, order, actor_user, actor_user_id)
        # 재시공 문은 관리자 뚫기로만 여기까지 온다 — 완료된 주문에 열린 건이 남지 않게 같은 거래에서 닫는다.
        close_remake_on_forced_complete(order, actor_user_id=actor_user_id)


def complete_order_as_cs(
    db: Any,
    order: Order,
    *,
    actor_user: Any,
    actor_user_id: Any,
    body: dict[str, Any],
    idempotency_key: Optional[str] = None,
    override: Any = None,
    punched: Optional[list] = None,
    expected_version: Optional[int] = None,
    close_remaining_items: bool = False,
) -> Optional[Refusal]:
    """CS/지방 정책으로 최종 완료한다. 성공은 None, 실패는 ``(본문, 상태 번호)``. 커밋은 호출자 소관.

    ``close_remaining_items`` 는 관리자 강제 변경 전용이다 — 사유(뚫기 사유 또는 본문 ``reason``)가
    있을 때만 남은 제품을 ``admin_override`` 로 찍고 넘긴다. 사유가 없으면 문지기가 그대로 막는다.
    """
    reason = override.reason if override is not None else str((body or {}).get("reason") or "").strip()
    close_items = _closing_items(actor_user, actor_user_id, reason, db) if close_remaining_items and reason else None
    # 지방 판정·보류·AS를 잠금 아래 재확인한다. 전이 엔진도 같은 트랜잭션의 잠금을 쓴다.
    if uses_regional_completion(order):
        db.refresh(order, with_for_update=True)
        if order.status == "DELETED" or order.deleted_at is not None:
            return {"success": False, "message": "주문을 찾을 수 없습니다."}, 404
    regional = uses_regional_completion(order)
    # 문을 지나며 행을 새로 읽을 수 있으니 떠날 단계는 먼저 적어 둔다. 그 사이 단계가 바뀌었으면 전이가 거절한다.
    from_stage = read_main_stage(order)
    failed = _completion_gate(db, order, actor_user_id, idempotency_key, override,
                              punched if punched is not None else [], regional, close_items=close_items)
    if failed is not None:
        return failed
    try:
        _move_to_completed(db, order, regional, from_stage, actor_user=actor_user, actor_user_id=actor_user_id,
                           body=body, idempotency_key=idempotency_key, override=override,
                           expected_version=expected_version)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error_response(exc)
    return None
