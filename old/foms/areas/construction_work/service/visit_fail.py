"""생산 중에 먼저 나간 방문이 시공을 못 했을 때의 처리."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.construction_work.queries.attempts import current_attempt, receipt_exists, sealed_evidence
from foms.areas.construction_work.service import undo as undo_log
from foms.areas.construction_work.service.fail import FailReport, apply_fail_side_effects
from foms.areas.construction_work.service.requests import (
    Reply,
    WorkRequest,
    audit_construction,
    request_hash,
    scope_hash,
)
from foms.areas.construction_work.service.visit_parts import (
    PRODUCTION_STAGES,
    refuse,
    remember_response,
    replayed,
    revision_refusal,
)
from foms.core.order_doc import RevisionError, execute_order_mutation
from foms.services.orders.construction_visit import VISITED_STATUS, split_flow_active
from foms.services.orders.state_axes import read_main_stage
from models import Order, OrderEvent

__all__ = ["evidence_reuse_blocked", "production_visit_fail_applies", "visit_fail_response"]

#: 단계는 두고 방문만 닫는 시공 불가를 영수증에 적는 이름.
_POLICY_CONSTRUCTION_VISIT_FAIL = "STATE_CONSTRUCTION_VISIT_FAIL"

#: 닫힌 방문의 상태. 이 방문들에 담긴 사진 · 서명은 다음 방문의 증빙으로 다시 쓰지 못한다.
_SEALED_STATUSES = (VISITED_STATUS, "REWORKED", "COMPLETED", "READY")
_ERR_VISIT_NOT_OPEN = "열린 방문이 없거나 단계가 바뀌었어요. 화면을 새로 열어 주세요"


def _as_int(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _sealed_attachment_ids(db: Any, order_id: int) -> set[int]:
    """이 주문의 닫힌 방문에 담긴 첨부 번호(시공 앞 · 뒤 사진과 서명)."""
    ids: set[int] = set()
    for evidence in sealed_evidence(db, order_id, _SEALED_STATUSES):
        if not isinstance(evidence, dict):
            continue
        for value in list(evidence.get("before") or []) + list(evidence.get("after") or []):
            ids.add(_as_int(value))
        ids.add(_as_int(evidence.get("signature_att_id")))
    ids.discard(None)
    return ids


def evidence_reuse_blocked(db: Any, order: Order, attachment_id: int) -> bool:
    """나눠 시공하는 주문에서 지난 방문의 사진 · 서명을 이번 방문의 증빙으로 다시 쓰려 하는가."""
    if not split_flow_active(order.structured_data):
        return False
    return int(attachment_id) in _sealed_attachment_ids(db, order.id)


def _production_split(order: Order) -> bool:
    return order.erp_stage_code in PRODUCTION_STAGES and split_flow_active(order.structured_data)


def production_visit_fail_applies(db: Any, order: Order, user_id: Any, idem_key: Optional[str]) -> bool:
    """[시공 불가]가 단계를 두고 방문만 닫는 경우인가. 생산 단계에 방문이 열려 있거나, 그 요청을 다시 보낸 것이다.

    주문을 잠그기 전에 갈 길만 고른다. 저장하기 바로 앞에서 :func:`visit_fail_response` 가 잠근 주문으로 다시 본다.
    """
    if not _production_split(order):
        return False
    return (current_attempt(db, order.id) is not None
            or receipt_exists(db, user_id, _POLICY_CONSTRUCTION_VISIT_FAIL, idem_key))


class _VisitNotOpen(Exception):
    """잠그고 다시 보니 그사이 방문이 닫혔거나 단계가 바뀌었다. 아무것도 저장하지 않는다."""


def visit_fail_response(db: Any, order_id: int, work: WorkRequest, report: FailReport) -> Reply:
    """방문만 닫는 [시공 불가]. 주문 단계는 그대로 두고 까닭과 다시 잡은 날을 남긴다."""
    closed: dict[str, Any] = {}

    def mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        closed.update(_close_visit(sess, orders[0], work, report))
        return {orders[0].id: [f"ORDER_DETAIL:{orders[0].id}", "ORDERS_INDEX"]}

    try:
        result = execute_order_mutation(
            db, actor_user_id=work.user_id, policy_id=_POLICY_CONSTRUCTION_VISIT_FAIL, order_ids=[order_id],
            scope_hash=scope_hash("CONSTRUCTION_VISIT_FAIL", order_id), request_hash=request_hash(work.body),
            mutation=mutate, idempotency_key=work.idem_key,
        )
    except _VisitNotOpen:
        db.rollback()
        return refuse(_ERR_VISIT_NOT_OPEN, 409, code="VISIT_NOT_OPEN")
    except RevisionError as exc:
        db.rollback()
        return revision_refusal(exc)

    stage, attempt_id = closed.get("stage", "PRODUCTION"), closed.get("attempt_id")
    payload = {
        "success": True, "message": f"시공 불가로 처리했어요. {report.label} — 단계는 그대로예요.",
        "new_status": stage, "reason": report.reason,
        "data": {"mode": "visit", "attempt_id": attempt_id}, "error": None,
    }
    if result.replayed:
        return replayed(db, result.body, payload)
    audit_construction(
        db.get(Order, order_id), "CONSTRUCTION_REWORK_REQUESTED", work.user_id, note=report.label,
        extra={"reason": report.reason, "detail": report.detail or None, "new_stage": stage,
               "attempt_id": attempt_id, "visit_only": True},
    )
    remember_response(db, result.read_receipt_id, payload)
    db.commit()
    return payload, 200


def _close_visit(sess: Any, order: Order, work: WorkRequest, report: FailReport) -> dict[str, Any]:
    """잠근 주문의 방문을 닫고 이벤트를 남긴다. 닫은 방문의 id 와 주문 단계를 돌려준다."""
    if not _production_split(order) or current_attempt(sess, order.id) is None:
        raise _VisitNotOpen()
    before = undo_log.capture(sess, order)
    stage = read_main_stage(order) or "PRODUCTION"
    attempt_id = apply_fail_side_effects(sess, order, work.user, report, keep_stage=stage)
    sess.add(OrderEvent(
        order_id=order.id, event_type="CONSTRUCTION_REWORKED",
        payload={"from": stage, "to": stage, "visit_only": True, "attempt_id": attempt_id,
                 "reason": report.summary()},
        created_by_user_id=work.user_id,
    ))
    undo_log.record(sess, order, before, action=undo_log.FAIL, user_id=work.user_id)
    return {"attempt_id": attempt_id, "stage": stage}
