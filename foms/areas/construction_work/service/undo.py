"""시공 처리의 마지막 한 단계를 취소한다.

처리마다 `capture` 로 앞 값을 떠 두고, 주문을 바꾼 뒤 `record` 로 취소 기록을 쌓는다. 취소는 맨 뒤 기록부터 하나씩 한다.
"""

from datetime import date
from typing import Any, Optional

from foms.areas.construction_work.schemas.undo import (
    AS_ACTIONS,
    AS_AGAIN,
    AS_REGISTER,
    COMPLETE,
    EVENT_CONSTRUCTION_UNDONE,
    FAIL,
    LABELS,
    POLICY_CONSTRUCTION_UNDO,
    START,
    VISIT,
    UndoError,
)
from foms.areas.construction_work.service.undo_check import finishes, pick_entry, undo_view
from foms.areas.construction_work.service.undo_record import as_register_hook, capture, record, start_evidence
from foms.areas.construction_work.service.undo_restore import reopen_remake, restore_attempt, restore_values
from foms.core.clock import now_utc_naive
from foms.core.order_doc import editing, execute_order_mutation
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.as_cycle_cancel import cancel_as_cycle
from foms.services.orders.order_transition_service import transition_order
from foms.services.orders.remake_service import reproject
from foms.services.orders.state_axes import read_logistics, read_main_stage
from models import Order, OrderEvent

__all__ = [
    "AS_AGAIN", "AS_REGISTER", "COMPLETE", "EVENT_CONSTRUCTION_UNDONE", "FAIL", "LABELS", "START", "VISIT",
    "UndoError", "as_register_hook", "capture", "record", "start_evidence", "undo_last", "undo_view",
]


def undo_last(db: Any, *, order_id: int, user: Any, undo_id: str, today: date, scope_hash: str,
              request_hash: str, idempotency_key: Optional[str] = None) -> dict[str, Any]:
    """맨 뒤 기록 하나를 되돌린다. 저장(commit)은 부르는 쪽이 한다.

    Returns:
        ``{action, label, stage, cycle_id, done_told, replayed}``. ``cycle_id`` 는 취소한 AS 건(없으면 None),
        ``done_told`` 는 처음 누를 때 시공 완료 알림이 나갔는지다. 같은 요청이 다시 왔으면 ``{replayed: True}`` 뿐이다.

    Raises:
        UndoError: 취소할 것이 없거나, 권한이 없거나, 그사이 주문이 바뀌었다.
    """
    uid = getattr(user, "id", None)
    undone: list[dict[str, Any]] = []

    def mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        order = orders[0]
        row = pick_entry(sess, order, user, undo_id, today)
        _restore_order(sess, order, row, user)
        undone.append(row)
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    execute_order_mutation(
        db, actor_user_id=uid, policy_id=POLICY_CONSTRUCTION_UNDO, order_ids=[order_id],
        scope_hash=scope_hash, request_hash=request_hash, mutation=mutate, idempotency_key=idempotency_key)
    if not undone:
        return {"replayed": True}
    row = undone[0]
    common = {"order_id": order_id, "actor_user_id": uid, "scope_hash": scope_hash, "request_hash": request_hash}
    _cancel_as(db, row, user, common)
    _restore_stage(db, row, common)
    order = db.get(Order, order_id)
    _restore_logistics(db, order, row, common)
    return {
        "replayed": False, "action": row["action"], "label": LABELS[row["action"]], "stage": read_main_stage(order),
        "cycle_id": row.get("cycle_id") if row["action"] in AS_ACTIONS else None,
        "done_told": row["action"] == COMPLETE and not row.get("closed"),
    }


def _moved(row: dict) -> bool:
    """그 처리가 주문 단계를 옮겼는가."""
    return row.get("stage_before") != row.get("stage_after")


def _restore_order(sess: Any, order: Order, row: dict, user: Any) -> None:
    """잠근 주문의 문서와 방문 기록을 누르기 전으로 되돌리고 이벤트를 남긴다. 단계는 여기서 옮기지 않는다."""
    before = row.get("before") or {}
    with editing(order) as doc:
        _drop_entry(doc["construction"], row["id"])
        if row["action"] not in AS_ACTIONS or row.get("closed"):
            restore_attempt(sess, row, before)
            restore_values(doc, row, before)
            reopen_remake(doc, before)
        _add_history(doc, stage=row.get("stage_before") if _moved(row) else read_main_stage(order),
                     by=getattr(user, "name", None) or "Unknown", note=LABELS[row["action"]])
    reproject(order)
    sync_erp_flat_columns(order, doc)
    sess.add(OrderEvent(
        order_id=order.id, event_type=EVENT_CONSTRUCTION_UNDONE,
        payload={"action": row["action"], "undo_id": row["id"], "attempt_id": row.get("attempt_id"),
                 "from": row.get("stage_after"), "to": row.get("stage_before"), "closed": bool(row.get("closed"))},
        created_by_user_id=getattr(user, "id", None)))
    sess.flush()


def _drop_entry(construction: dict, entry_id: Any) -> None:
    """그 기록과 그 뒤에 쌓인 기록을 버린다."""
    rows = construction["undo"]
    at = next(i for i, r in enumerate(rows) if isinstance(r, dict) and r.get("id") == entry_id)
    construction["undo"] = rows[:at]


def _add_history(doc: dict, *, stage: Any, by: str, note: str) -> None:
    """주문 이력에 취소했다는 줄을 더한다."""
    workflow = doc.get("workflow") if isinstance(doc.get("workflow"), dict) else {}
    history = workflow.get("history") if isinstance(workflow.get("history"), list) else []
    history.append({"stage": stage, "updated_at": now_utc_naive().isoformat(), "updated_by": by, "note": note})
    workflow["history"] = history
    doc["workflow"] = workflow


def _cancel_as(db: Any, row: dict, user: Any, common: dict[str, Any]) -> None:
    """AS 접수를 취소하는 것이면 그 AS 건도 취소한다."""
    if row["action"] not in AS_ACTIONS:
        return
    cancel_as_cycle(db, reason="잘못 접수해서 취소", actor_name=getattr(user, "name", None) or "",
                    cycle_id=row["cycle_id"], **common)
    db.flush()


def _restore_stage(db: Any, row: dict, common: dict[str, Any]) -> None:
    """처리가 주문 단계를 옮겼으면 앞 단계로 되돌린다."""
    if not _moved(row):
        return
    transition_order(db, command_id="CONSTRUCTION_UNDO", expected_from=row["stage_after"],
                     target_value=row["stage_before"], reason=LABELS[row["action"]],
                     source_screen="erp_construction_dashboard", **common)
    db.flush()


def _restore_logistics(db: Any, order: Any, row: dict, common: dict[str, Any]) -> None:
    """시공을 완료하며 비워진 출고 상태를 되살린다. 그사이 새 상태가 적혔으면 그대로 둔다."""
    logistics = (row.get("before") or {}).get("logistics") or "NONE"
    if logistics == "NONE" or not finishes(row) or row["action"] == VISIT or read_logistics(order) != "NONE":
        return
    transition_order(db, command_id="SET_LOGISTICS_STATUS", expected_from="NONE", target_value=logistics, **common)
    db.flush()
