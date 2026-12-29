"""상태 칸을 고칠 때만 지나는 문과 단계 옮기기."""

from __future__ import annotations

from typing import Any

from foms.areas.order_field.service.field_effects import complete_order_by_cs_override
from foms.areas.order_field.service.field_values import build_order_update_response, ensure_path
from foms.areas.order_field.service.field_writers import Answer, FieldEdit
from foms.areas.order_rules.service.complete_path import rejects_completed_field_write
from foms.areas.order_rules.service.items_construction_gate import (
    items_gate_blocks_locked,
    items_open_body,
)
from foms.areas.order_rules.service.logistics_overlay import should_canonicalize_logistics_status
from foms.areas.order_rules.service.stage_moves import (
    DEDICATED_COMMAND_MESSAGE,
    OVERRIDE_BLOCK_MESSAGE,
    current_stage_for_order,
    normalize_main_stage,
    requires_dedicated_command,
    requires_privileged_override,
)
from foms.areas.order_rules.service.state_axes import as_overlay_outranks_status_write
from foms.areas.order_rules.service.status_constants import (
    is_logistics_board_status,
    should_sync_workflow_stage_on_status,
)
from foms.areas.order_stage.service.admin_override import (
    GATE_STEPS_INCOMPLETE,
    record_admin_override_event,
)
from foms.areas.order_stage.service.status import (
    apply_canonical_main_stage,
    should_canonicalize_main_status,
)
from foms.areas.order_stage.service.status_common import idempotency_key_of
from foms.areas.order_stage.service.status_logistics import (
    apply_canonical_logistics,
    close_logistics_or_error,
    completed_logistics_response,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_hold.ask import reason_needed_body
from foms.services.order_hold.gate import needs_reason
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.production.complete_move import production_complete_move_block

#: 감사 줄에 남는 이 주소의 이름.
ROUTE_NAME = "orders.update_order_field"


def answer_status_without_plain_write(edit: FieldEdit) -> Answer | None:
    """상태 칸을 여느 칸처럼 쓰면 안 되는 경우를 먼저 답한다. 해당 없으면 None.

    보류는 까닭 없이 걸지 않고 보류 창을 띄우게 한다.
    열린 AS 가 있으면 쓰지 않고 지금 상태로 답한다(거절이 아니다. 보드 체크리스트 저장은 여느 일이고,
    거절 배너는 저절로 닫혀 아무도 못 본다). 시공이 덜 끝난 제품이 있으면 뚫기로도 못 넘는다.
    완료는 CS 완료와 같은 길로만 쓴다.
    """
    db, order, value = edit.db, edit.order, edit.value
    if needs_reason(value):
        return reason_needed_body(), 409
    if as_overlay_outranks_status_write(order, value):
        return _status_answer(order)
    if items_gate_blocks_locked(db, order, value):
        return items_open_body(order), 409
    # 권한이 아니라 길과 상태가 어긋난 것이라 403 이 아니라 409 다.
    if rejects_completed_field_write(order, value):
        refused = complete_order_by_cs_override(
            db, order, edit.user, edit.user_id, edit.data, edit.override, edit.punched)
        if refused is not None:
            return refused
        db.commit()
        return _status_answer(order)
    return None


def _status_answer(order: Any) -> Answer:
    """지금 저장돼 있는 상태로 만든 성공 답."""
    body = build_order_update_response(
        order, "status", getattr(order, "status", None), getattr(order, "structured_data", None) or {})
    return body, 200


def move_stage(edit: FieldEdit) -> Answer | None:
    """ERP 주문의 상태 칸 쓰기. 문을 지나고, 단계 전환으로 남길 것은 전환 함수에 맡긴다.

    전환 함수가 옮겼으면 ``edit.transitioned`` 를 켠다. 막히면 ``(본문, 상태 번호)`` 를 준다.
    """
    refused = _pass_stage_gates(edit)
    if refused is not None:
        return refused
    db, order, value = edit.db, edit.order, edit.value
    actor_id = getattr(edit.user, "id", None)
    # 완료된 주문에는 물류 값을 못 찍는다. 본 단계를 쓰기 전에는 남은 물류 표시를 먼저 닫는다
    # (남기면 '설치예정'이 되살아난다).
    blocked = completed_logistics_response(order, value)
    if blocked is not None:
        return blocked
    failed = close_logistics_or_error(db, order, value, actor_user_id=actor_id)
    if failed is not None:
        return failed
    if should_canonicalize_logistics_status(order, value):
        failed = apply_canonical_logistics(
            db, order, value, actor_user_id=actor_id, body=edit.data, idempotency_key=_request_key(edit))
    elif should_canonicalize_main_status(order, value):
        failed = apply_canonical_main_stage(
            db, order, normalize_main_stage(value),
            actor_user_id=actor_id, body=edit.data, idempotency_key=_request_key(edit))
    else:
        return None
    if failed is None:
        edit.transitioned = True
    return failed


def _request_key(edit: FieldEdit) -> str | None:
    """같은 요청을 두 번 처리하지 않게 하는 열쇠. 머리글이 먼저고 없으면 본문에서 찾는다."""
    return idempotency_key_of(edit.read_key_header(), edit.data)


def _pass_stage_gates(edit: FieldEdit) -> Answer | None:
    """단계를 옮기는 쓰기가 막히는 문. 관리자 뚫기가 있으면 뚫은 것을 기록하고 지나간다."""
    order, value = edit.order, edit.value
    # 물류 보드의 값(설치예정 · 완료 · AS 따위)은 이 문을 보지 않는다.
    if is_logistics_board_status(value):
        return None
    gate = _blocking_gate(order, value)
    if gate is None:
        return None
    name, refusal = gate
    if edit.override is None:
        return refusal
    edit.punched.append(name)
    record_admin_override_event(
        edit.db, order, override=edit.override, gates=list(edit.punched),
        route=ROUTE_NAME, axis="MAIN",
        from_value=current_stage_for_order(order), to_value=value,
    )
    return None


def _blocking_gate(order: Any, value: Any) -> tuple[str, Answer] | None:
    """이 쓰기를 막는 문 하나의 ``(문 이름, 거절 답)``. 없으면 None. 세 문은 서로 겹치지 않는다."""
    stage = current_stage_for_order(order)
    # 뒤로 가거나 건너뛰는 이동.
    if requires_privileged_override(stage, value):
        return "OVERRIDE_BLOCK", ({"success": False, "message": OVERRIDE_BLOCK_MESSAGE}, 403)
    # 바로 다음 단계로 가는 이동 가운데 전용 버튼으로만 하는 것.
    if requires_dedicated_command(stage, value):
        return "COMMAND_REQUIRED", (
            {"success": False, "code": "COMMAND_REQUIRED", "message": DEDICATED_COMMAND_MESSAGE}, 409)
    # 생산에서 시공으로 가려면 [제작 완료] 단추와 같이 검수까지 끝나 있어야 한다.
    steps_blocked = production_complete_move_block(order, stage, value)
    if steps_blocked is not None:
        return GATE_STEPS_INCOMPLETE, (steps_blocked, 409)
    return None


def write_stage_into_doc(edit: FieldEdit) -> None:
    """전환 함수를 거치지 않은 상태 쓰기에서, 주문 내용의 단계도 같은 값으로 맞춘다."""
    if not (edit.is_erp and isinstance(edit.doc, dict) and not edit.transitioned):
        return
    value = edit.value
    # '설치예정' 같은 물류 값은 단계가 아니다. 단계 칸에 쓰지 않는다.
    if not should_sync_workflow_stage_on_status(value):
        return
    workflow = ensure_path(edit.doc, "workflow")
    stage_before = workflow.get("stage")
    workflow["stage"] = value
    workflow["stage_updated_at"] = now_utc_naive().isoformat()
    # 생산 밖으로 나가면 도면팀 [수정 시작] 표시도 같은 쓰기에서 지운다.
    release_on_stage_exit(edit.db, edit.order.id, edit.doc, from_stage=stage_before, to_stage=value,
                          user_id=getattr(edit.user, "id", None), at=workflow["stage_updated_at"] + "Z")
    edit.doc_changed = True
