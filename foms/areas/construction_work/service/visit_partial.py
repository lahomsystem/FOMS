"""나눠 시공하는 주문의 방문 하나를 닫는다. 남은 제품이 있어 주문 단계는 그대로다."""

from __future__ import annotations

import uuid
from typing import Any, NamedTuple, Optional

from foms.areas.construction_work.queries.attempts import current_attempt
from foms.areas.construction_work.schemas.policy import COMPLETE_ROUTE
from foms.areas.construction_work.service import undo as undo_log
from foms.areas.construction_work.service.requests import (
    Reply,
    audit_construction,
    live_evidence,
    record_override,
    request_hash,
    scheduled_date,
    scope_hash,
)
from foms.areas.construction_work.service.visit_parts import (
    POLICY_VISIT,
    Visit,
    clear_evidence,
    item_done_event,
    mark_items,
    remember_response,
    replayed,
    revision_refusal,
    user_name,
)
from foms.core.clock import now_utc_naive
from foms.core.order_doc import RevisionError, editing, execute_order_mutation, read_doc
from foms.services.orders.construction_visit import (
    PARTIAL_VISIT_NOTE_PREFIX,
    VISITED_STATUS,
    names_for_uids,
    partial_visit_note,
    remaining_entries,
)
from foms.services.orders.item_construction_done import remaining_summary
from foms.services.orders.state_axes import read_main_stage
from models import Order, OrderConstructionAttempt, OrderEvent

CONSTRUCTION_VISIT_DONE = "CONSTRUCTION_VISIT_DONE"


class _Saved(NamedTuple):
    """방문을 닫으며 남긴 것. 답과 감사 기록에 쓴다."""

    attempt_id: str
    marked: list[str]
    names: list[str]
    summary: str


def partial_visit(db: Any, order: Order, visit: Visit) -> Reply:
    """고른 제품만 '시공 끝'으로 두고 방문을 닫는다. 주문이 끝난 것은 아니라서 알림은 보내지 않는다."""
    work = visit.work
    saved: list[_Saved] = []

    def mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        saved.append(_save_visit(sess, orders[0], visit))
        return {orders[0].id: [f"ORDER_DETAIL:{orders[0].id}", "ORDERS_INDEX"]}

    try:
        result = execute_order_mutation(
            db, actor_user_id=work.user_id, policy_id=POLICY_VISIT, order_ids=[order.id],
            scope_hash=scope_hash("CONSTRUCTION_VISIT", order.id), request_hash=request_hash(work.body),
            mutation=mutate, idempotency_key=work.idem_key,
        )
    except RevisionError as exc:
        db.rollback()
        return revision_refusal(exc)

    payload = _payload(order, saved[0] if saved else None)
    if result.replayed:
        return replayed(db, result.body, payload)
    done = saved[0]
    audit_construction(
        order, CONSTRUCTION_VISIT_DONE, work.user_id, note=" · ".join(done.names) or None,
        extra={"attempt_id": done.attempt_id, "date": visit.day_iso, "item_uids": done.marked,
               "remaining_summary": done.summary, "completion_note": visit.note or None},
    )
    record_override(db, order, work, visit.punched, route=COMPLETE_ROUTE, axis="CONSTRUCTION")
    remember_response(db, result.read_receipt_id, payload)
    db.commit()
    return payload, 200


def _payload(order: Order, done: Optional[_Saved]) -> dict[str, Any]:
    """남은 제품을 알려 주는 답. 다시 보낸 요청이면 `done` 이 없다."""
    doc = read_doc(order.structured_data)
    summary = remaining_summary(doc)
    return {
        "success": True,
        "message": f"{PARTIAL_VISIT_NOTE_PREFIX}으로 기록했어요." + (f" 남은 시공: {summary}" if summary else ""),
        "data": {"mode": "visit", "remaining_summary": summary, "remaining": remaining_entries(doc),
                 "attempt_id": done.attempt_id if done else None, "done_item_uids": done.marked if done else []},
        "error": None,
    }


def _save_visit(sess: Any, order: Order, visit: Visit) -> _Saved:
    """잠근 주문에 끝낸 제품 · 방문 기록 · 이력 · 이벤트 · 취소할 때 쓸 앞 값을 남긴다."""
    user_id = visit.work.user_id
    before = undo_log.capture(sess, order)
    with editing(order) as doc:
        attempt = current_attempt(sess, order.id) or _add_closed_attempt(sess, order.id, doc)
        marked = mark_items(doc, visit, attempt.id)
        _seal_visit_attempt(attempt, doc, marked, visit)  # 사진 · 서명 칸을 비우기 전에 옮겨 담는다.
        clear_evidence(doc)
        names = names_for_uids(doc, marked)
        _add_history(order, doc, names, visit)
    summary = remaining_summary(doc)
    sess.add(item_done_event(order.id, marked, names, visit.day_iso, attempt.id, user_id))
    sess.add(OrderEvent(
        order_id=order.id, event_type=CONSTRUCTION_VISIT_DONE,
        payload={"attempt_id": attempt.id, "date": visit.day_iso, "item_uids": marked, "names": names,
                 "remaining_summary": summary},
        created_by_user_id=user_id,
    ))
    undo_log.record(sess, order, before, action=undo_log.VISIT, user_id=user_id, day=visit.day_iso,
                    attempt_id=attempt.id)
    return _Saved(attempt.id, marked, names, summary)


def _add_closed_attempt(sess: Any, order_id: int, doc: dict[str, Any]) -> OrderConstructionAttempt:
    """[시공 시작]을 누르지 않고 끝낸 방문도 기록에 남도록 닫힌 방문을 하나 만든다."""
    attempt = OrderConstructionAttempt(id=str(uuid.uuid4()), order_id=order_id, status=VISITED_STATUS,
                                       is_current=False, scheduled_date=scheduled_date(doc))
    sess.add(attempt)
    return attempt


def _seal_visit_attempt(attempt: OrderConstructionAttempt, doc: dict[str, Any], marked: list[str],
                        visit: Visit) -> None:
    """방문 기록을 닫고 사진 · 서명과 끝낸 제품을 담는다."""
    snapshot = live_evidence(doc)
    snapshot["visit"] = {"date": visit.day_iso, "item_uids": list(marked)}
    attempt.evidence = snapshot
    attempt.status = VISITED_STATUS
    attempt.is_current = False
    attempt.completed_at = now_utc_naive()
    attempt.completed_by = getattr(visit.work.user, "name", None)
    if visit.note:
        attempt.completion_note = visit.note


def _add_history(order: Order, doc: dict[str, Any], names: list[str], visit: Visit) -> None:
    """진행 이력에 이번 방문 한 줄을 더한다."""
    note = partial_visit_note(names, doc)
    if visit.note:
        note += " | 코멘트: " + visit.note[:100]
    workflow = doc.get("workflow") if isinstance(doc.get("workflow"), dict) else {}
    history = workflow.get("history") if isinstance(workflow.get("history"), list) else []
    history.append({"stage": read_main_stage(order) or "CONSTRUCTION", "updated_at": now_utc_naive().isoformat(),
                    "updated_by": user_name(visit.work.user), "note": note})
    workflow["history"] = history
    doc["workflow"] = workflow
