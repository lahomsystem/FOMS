"""고객컨펌 완료로 단계를 옮기고, 확정한 일을 주문과 기록에 남긴다. 저장(commit)은 모두 부른 쪽이 한다."""

from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.confirm_partial import PartialConfirmPlan, cancel_event_payload
from foms.areas.drawing_confirm.queries.receipt import add_order_event
from foms.areas.drawing_confirm.queries.revision import add_log
from foms.areas.drawing_confirm.service.receipt_document import (
    write_cancelled_items,
    write_confirmed,
    write_drawing_history,
)
from foms.areas.drawing_confirm.service.revision_source import attach_customer_ok
from foms.core.order_doc import read_doc
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.order_transition_service import StageConflictError, transition_order
from foms.services.orders.revision import execute_single_order_write
from foms.services.orders.state_axes import read_main_stage
from models import Order

#: 고객컨펌 완료로 단계를 옮기는 명령의 이름. 명령은 옛 파일이 이미 등록해 두었다.
DRAWING_RECEIPT_CONFIRM = "DRAWING_RECEIPT_CONFIRM"

#: 단계를 옮긴 확정이 처리 기록에 남기는 이름.
POLICY_DRAWING_RECEIPT_CONFIRM = "STATE_DRAWING_RECEIPT_CONFIRM"

#: 단계를 그대로 둔 확정이 처리 기록에 남기는 이름.
POLICY_DRAWING_RECEIPT_KEEP_STAGE = "DRAWING_RECEIPT_CONFIRM_KEEP_STAGE"


def receipt_scope_hash(order_id: int) -> str:
    """어느 주문의 고객컨펌 완료인지 나타내는 sha256 값. 처리 기록에 남긴다."""
    return hashlib.sha256(
        f"{DRAWING_RECEIPT_CONFIRM}:{order_id}".encode("utf-8")
    ).hexdigest()


def receipt_request_hash(body: dict[str, Any]) -> str:
    """요청 본문의 sha256 값. 같은 열쇠로 다른 본문이 오면 알아챈다."""
    canonical = json.dumps(body or {}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def advance_receipt_stage(db: Session, order: Order, *, actor_user_id: int, body: dict[str, Any]) -> bool:
    """도면 단계면 고객컨펌 단계로 옮긴다. 옮겼으면 ``True`` 다.

    다시 보낸 도면을 고객컨펌 · 생산 단계에서 확정할 때는 옮기지 않는다. 옮기면 단계가 뒤로 돌아간다.
    단계를 옮기다 난 예외(``TransitionError`` · ``RevisionError``)는 부른 쪽이 되감고 답한다.
    """
    if read_main_stage(order) != "DRAWING":
        return False
    transition_order(
        db,
        command_id=DRAWING_RECEIPT_CONFIRM,
        order_id=int(order.id),
        actor_user_id=actor_user_id,
        expected_from="DRAWING",
        target_value="CONFIRM",
        scope_hash=receipt_scope_hash(int(order.id)),
        request_hash=receipt_request_hash(body),
        reason="도면 수령 확인",
        source_screen="erp_drawing_dashboard",
    )
    return True


def write_receipt_structured(
    db: Session, order: Order, s_data: dict[str, Any], *, actor_user_id: int, stage_moving: bool,
    body: dict[str, Any] | None = None,
) -> None:
    """고친 문서를 주문에 넣고 목록에 쓰는 칸도 맞춘다. 주문은 부른 쪽이 먼저 잠가 둔다.

    단계를 옮겼으면(``stage_moving``) 그때 이미 판 번호가 올랐으므로 그대로 넣는다.
    단계가 그대로면 여기서 판 번호를 하나 올린다.
    """
    final_sd = copy.deepcopy(s_data)
    attach_customer_ok(final_sd, body)

    def _apply(target: Order) -> None:
        """잠근 주문에 고친 문서를 넣는다."""
        target.structured_data = final_sd
        flag_modified(target, "structured_data")
        sync_erp_flat_columns(target, final_sd)

    if stage_moving:
        _apply(order)
        return
    execute_single_order_write(
        db, order_id=int(order.id), actor_user_id=actor_user_id,
        policy_id=POLICY_DRAWING_RECEIPT_KEEP_STAGE, payload=body or {},
        write=_apply,
    )


def receipt_transition_error(exc: Exception) -> tuple[str, int]:
    """단계를 옮기다 난 예외를 답에 쓸 (오류 코드, HTTP 상태)로 바꾼다."""
    code = ("INVALID_STAGE" if isinstance(exc, StageConflictError)
            else getattr(exc, "error_code", "TRANSITION_ERROR"))
    return code, int(getattr(exc, "status_code", 409))


def record_drawing_receipt(
    db: Session, order: Order, *, actor_user_id: int, actor_name: str, old_drawing_status: Any, old_stage: Any,
    stage_moved: bool, body: dict[str, Any] | None, partial_plan: PartialConfirmPlan | None = None,
    emergency_override: bool = False, override_reason: str | None = None, source_screen: str = "erp_drawing_dashboard",
) -> str:
    """고객컨펌 완료를 주문 문서 · 이벤트 · 감사 기록에 남기고, 완료한 뒤의 단계를 돌려준다.

    :func:`advance_receipt_stage` 를 부른 뒤에 부른다. 직원과 협력사가 같은 기록을 남기며,
    협력사가 확인하면 ``actor_name`` 은 "이름 (협력사)" 이고 ``source_screen`` 은 협력사 화면이다.
    """
    order_id = int(order.id)
    next_stage = read_main_stage(order) or old_stage or 'CONFIRM'

    # 단계를 옮기면 주문 문서가 새로 바뀌므로 지금 문서를 다시 읽는다.
    s_data = copy.deepcopy(read_doc(order.structured_data))
    request_at = write_confirmed(s_data, actor_name=actor_name, next_stage=next_stage, stage_moved=stage_moved)
    summary = write_cancelled_items(s_data, partial_plan, actor_user_id=actor_user_id, request_at=request_at)
    write_drawing_history(
        db, order_id, s_data, actor_user_id=actor_user_id, actor_name=actor_name, partial_summary=summary)
    write_receipt_structured(
        db, order, s_data, actor_user_id=actor_user_id, stage_moving=stage_moved, body=body)

    add_order_event(db, order_id, 'DRAWING_STATUS_CHANGED', {
        'domain': 'SALES_DOMAIN',
        'action': 'DRAWING_STATUS_CHANGED',
        'target': 'drawing_status',
        'before': old_drawing_status,
        'after': 'CONFIRMED',
        'change_method': 'API',
        'source_screen': source_screen,
        'reason': '도면 수령 확인',
        'is_override': emergency_override,
        'override_reason': override_reason if emergency_override else None,
    }, actor_user_id)
    if partial_plan is not None and summary is not None and summary['cancelled_item_uids']:
        payload = cancel_event_payload(partial_plan, summary)
        add_order_event(db, order_id, 'ITEM_CANCELLED_AT_CONFIRM', payload, actor_user_id)
    add_log(db, actor_user_id, _log_text(order_id, old_stage, next_stage, stage_moved=stage_moved))
    return next_stage


def _log_text(order_id: int, old_stage: Any, next_stage: str, *, stage_moved: bool) -> str:
    """감사 기록에 남기는 글."""
    if stage_moved:
        return f"주문 #{order_id} 도면 확정 및 단계 이동 ({old_stage} -> {next_stage})"
    return (f"주문 #{order_id} 도면 확정(단계 유지 {next_stage}) — 전달된 도면이 "
            "도면 단계 밖에서 확정되어 단계를 되돌리지 않았다.")


__all__ = [
    "DRAWING_RECEIPT_CONFIRM",
    "POLICY_DRAWING_RECEIPT_CONFIRM",
    "POLICY_DRAWING_RECEIPT_KEEP_STAGE",
    "advance_receipt_stage",
    "receipt_transition_error",
    "record_drawing_receipt",
    "receipt_scope_hash",
    "receipt_request_hash",
    "write_receipt_structured",
]
