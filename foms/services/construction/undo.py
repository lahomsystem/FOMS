"""시공 탭 처리 단계 취소 — 마지막에 누른 단추부터 한 단계씩 되돌린다.

사장님 2026-12-22 "시공 탭 관련 모든 단계에 되돌아갈수 있는 취소 버튼도 만들어놔".
설계서 docs/specs/2026-12-22-construction-undo_SPEC.md.

각 단추는 주문을 바꾸기 전에 :func:`capture` 로 덮어쓸 칸만 떠 두고, 다 바꾼 뒤 같은 거래에서
:func:`record` 로 ``structured_data.construction.undo`` 에 한 줄을 쌓는다(최근 5개). 취소는
:func:`undo_last` 가 맨 뒤 한 줄만 되돌린다. 그사이 다른 사람이 바꾼 칸은 덮지 않는다
(지금 값이 그 단추가 남긴 값과 같을 때만 앞 값으로 돌린다). 커밋은 부르는 쪽이 한다.
"""
from __future__ import annotations

import copy
import re
import uuid
from datetime import date
from typing import Any, Callable, Optional

from sqlalchemy import func
from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.installer_pay.statements import is_month_closed
from foms.services.orders.as_cancel_policy import user_may_cancel_as
from foms.services.orders.as_cycle_cancel import cancel_as_cycle, open_drawing_round_blocks
from foms.services.orders.as_cycle_service import AS_RECEIVED, current_cycle
from foms.services.orders.as_cycle_status import cycle_status
from foms.services.orders.item_construction_done import DONE_KEY, done_map
from foms.services.orders.order_transition_service import COMMAND_REGISTRY, TransitionCommand, transition_order
from foms.services.orders.remake_service import reproject
from foms.services.orders.remake_state import open_cycle as open_remake
from foms.services.orders.revision import execute_order_mutation
from foms.services.orders.state_axes import AXIS_MAIN, MAIN_PIPELINE_CODES, read_logistics, read_main_stage
from models import Order, OrderConstructionAttempt, OrderEvent

POLICY_CONSTRUCTION_UNDO = "STATE_CONSTRUCTION_UNDO"
EVENT_CONSTRUCTION_UNDONE = "CONSTRUCTION_UNDONE"

START, VISIT, COMPLETE, FAIL, AS_REGISTER, AS_AGAIN = "start", "visit", "complete", "fail", "as", "as_again"

#: 단추 글자(설계서 표).
LABELS = {
    START: "시공 시작 취소",
    VISIT: "오늘 시공 끝 취소",
    COMPLETE: "시공 완료 취소",
    FAIL: "시공 불가 취소",
    AS_REGISTER: "AS 접수 취소",
    AS_AGAIN: "추가AS 취소",
}
_AS_ACTIONS = (AS_REGISTER, AS_AGAIN)
#: 남겨 두는 기록 수.
KEEP = 5
#: [시공 시작]을 취소할 때 이미 올린 사진이 있으면 켠다 — 다음 [시공 시작]이 사진 칸을 비우지 않는다.
KEEP_EVIDENCE = "keep_evidence"
#: 시공 불가를 받은 팀이 일을 시작했다는 이벤트 앞글자.
_RECEIVER_EVENTS = ("DRAWING_", "PRODUCTION_", "MEASUREMENT_", "PACKING_", "QUEST_")
#: 앞 값으로 되돌리는 칸.
_PATHS = (
    ("construction", "evidence"),
    ("schedule", "construction", "date"),
    ("schedule", "construction", "rescheduled"),
    ("schedule", "construction", "reschedule_reason"),
    ("workflow", "rework_reason"),
)
_VISIT_STAGES = ("PRODUCTION", "CONSTRUCTION")

COMMAND_REGISTRY.setdefault(
    "CONSTRUCTION_UNDO",
    TransitionCommand(
        command_id="CONSTRUCTION_UNDO", policy_id="STATE_CONSTRUCTION_UNDO_STAGE", axis=AXIS_MAIN,
        from_values=tuple(MAIN_PIPELINE_CODES), to_values=tuple(MAIN_PIPELINE_CODES),
        event_type="CONSTRUCTION_STAGE_RESTORED", effect_type="STAGE_NOTIFICATION",
    ),
)


class UndoError(ValueError):
    """취소할 수 없는 까닭(화면에 그대로 보인다)."""

    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


# --------------------------------------------------------------------------- #
# 칸 읽고 쓰기
# --------------------------------------------------------------------------- #
def _get(sd: Any, path: tuple) -> list:
    """``[있나, 값]``."""
    node = sd
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return [False, None]
        node = node[key]
    return [True, copy.deepcopy(node)]


def _put(sd: dict, path: tuple, state: list) -> None:
    node = sd
    for key in path[:-1]:
        child = node.get(key)
        if not isinstance(child, dict):
            if not state[0]:
                return
            child = node[key] = {}
        node = child
    if state[0]:
        node[path[-1]] = copy.deepcopy(state[1])
    else:
        node.pop(path[-1], None)


def _snapshot(sd: Any) -> dict[str, list]:
    return {".".join(path): _get(sd, path) for path in _PATHS}


def _sd(order: Any) -> dict:
    value = getattr(order, "structured_data", None)
    return value if isinstance(value, dict) else {}


def _current_attempt(db: Any, order_id: int) -> Optional[OrderConstructionAttempt]:
    return (db.query(OrderConstructionAttempt)
            .filter(OrderConstructionAttempt.order_id == order_id,
                    OrderConstructionAttempt.is_current.is_(True))
            .first())


def _as_cycle_count(sd: dict) -> int:
    lifecycle = sd.get("as_lifecycle")
    cycles = lifecycle.get("cycles") if isinstance(lifecycle, dict) else None
    return len(cycles) if isinstance(cycles, list) else 0


def _remake_id(sd: dict) -> Optional[str]:
    cycle = open_remake(sd)
    return str(cycle.get("cycle_id")) if cycle else None


def _has_evidence(sd: dict) -> bool:
    evidence = _get(sd, ("construction", "evidence"))[1]
    return isinstance(evidence, dict) and bool(
        evidence.get("before") or evidence.get("after") or evidence.get("signature_att_id"))


# --------------------------------------------------------------------------- #
# 쌓기 — 단추 쪽이 부른다
# --------------------------------------------------------------------------- #
def capture(db: Any, order: Any) -> dict[str, Any]:
    """단추가 주문을 바꾸기 **전에** 부른다. 되돌릴 때 쓸 앞 값을 떠 둔다(쓰기 없음)."""
    sd = _sd(order)
    attempt = _current_attempt(db, order.id)
    remake = open_remake(sd)
    return {
        "stage": read_main_stage(order),
        "values": _snapshot(sd),
        "done_uids": sorted(done_map(sd)),
        "logistics": read_logistics(order),
        "attempt_id": attempt.id if attempt is not None else None,
        "remake": {"id": str(remake.get("cycle_id")), "status": remake.get("status")} if remake else None,
        "fail_count": len(sd.get("construction_fail_history") or []),
    }


def _push(sd: dict, entry: dict) -> None:
    construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    rows = [r for r in construction.get("undo") or [] if isinstance(r, dict)]
    construction["undo"] = (rows + [entry])[-KEEP:]
    if entry["action"] != START:
        construction.pop(KEEP_EVIDENCE, None)
    sd["construction"] = construction


def _entry(db: Any, order: Any, sd: dict, before: dict, *, action: str, user_id: Any,
           day: Optional[str], attempt_id: Optional[str]) -> dict[str, Any]:
    now = now_kst()
    had = set(before.get("done_uids") or [])
    return {
        "id": str(uuid.uuid4()), "action": action, "at": now.isoformat(timespec="seconds"), "by_id": user_id,
        "attempt_id": attempt_id, "stage_before": before.get("stage"), "stage_after": read_main_stage(order),
        "day": day or now.date().isoformat(),
        "before": before, "after": _snapshot(sd),
        "marked": sorted(uid for uid in done_map(sd) if uid not in had),
        "as_count": _as_cycle_count(sd), "remake_id": _remake_id(sd),
        "event_id": db.query(func.max(OrderEvent.id)).filter(OrderEvent.order_id == order.id).scalar() or 0,
    }


def record(db: Any, order: Any, before: dict, *, action: str, user_id: Any, day: Optional[str] = None,
           attempt_id: Optional[str] = None) -> None:
    """단추가 주문을 다 바꾼 **뒤** 같은 거래에서 부른다. 취소할 수 있게 한 줄을 쌓는다.

    ``attempt_id`` 는 그 단추가 새로 만든 방문 줄(없으면 앞에서 열려 있던 줄)이다.
    """
    db.flush()
    sd = copy.deepcopy(_sd(order))
    _push(sd, _entry(db, order, sd, before, action=action, user_id=user_id, day=day,
                     attempt_id=attempt_id or before.get("attempt_id")))
    order.structured_data = sd
    flag_modified(order, "structured_data")


def as_register_hook(db: Any, order: Any, before: dict, *, user_id: Any, closed: bool) -> Callable[[dict], None]:
    """시공 탭 AS 접수의 새 건 hook — 접수와 같은 거래에서 취소 기록을 쌓는다.

    ``closed`` 는 접수 앞에서 시공이 완료로 닫혔나.
    """
    def _hook(sd: dict) -> None:
        action = AS_AGAIN if _as_cycle_count(sd) > 1 else AS_REGISTER
        entry = _entry(db, order, sd, before, action=action, user_id=user_id, day=None,
                       attempt_id=before.get("attempt_id"))
        entry.update(cycle_id=str((current_cycle(sd) or {}).get("cycle_id") or ""),
                     closed=bool(closed))
        _push(sd, entry)

    return _hook


def start_evidence(construction: dict, fresh: dict) -> dict:
    """[시공 시작]이 쓸 사진 칸 — 앞서 시작을 취소하며 남긴 사진이 있으면 그대로, 아니면 빈 칸."""
    kept = construction.pop(KEEP_EVIDENCE, None)
    evidence = construction.get("evidence")
    return evidence if kept and isinstance(evidence, dict) else fresh


# --------------------------------------------------------------------------- #
# 고르기 · 권한 · 막기
# --------------------------------------------------------------------------- #
def _cycle_alive(sd: dict, cycle_id: str) -> bool:
    cycles = (sd.get("as_lifecycle") or {}).get("cycles") or []
    return any(isinstance(c, dict) and str(c.get("cycle_id")) == cycle_id for c in cycles)


def _top(sd: dict) -> Optional[dict]:
    """취소할 맨 뒤 기록. AS 접수가 다른 화면에서 이미 취소됐으면 남은 시공 완료 몫만, 그것도 없으면 그 앞 기록."""
    rows = (sd.get("construction") or {}).get("undo") if isinstance(sd.get("construction"), dict) else None
    for row in reversed(rows if isinstance(rows, list) else []):
        if not isinstance(row, dict) or row.get("action") not in LABELS:
            continue
        if row["action"] in _AS_ACTIONS and not _cycle_alive(sd, str(row.get("cycle_id"))):
            if not row.get("closed"):
                continue
            return {**row, "action": COMPLETE, "as_count": int(row.get("as_count") or 1) - 1}
        return row
    return None


def _may_undo(row: dict, user: Any, today: date) -> bool:
    """누른 본인은 그날만, 사무실은 언제든(사장님 2026-12-22). AS 접수의 사무실 몫은 지금 접수 취소 권한 그대로."""
    if user is None:
        return False
    if row["action"] in _AS_ACTIONS:
        if user_may_cancel_as(user):
            return True
    elif can_edit_erp(user):
        return True
    return row.get("by_id") == getattr(user, "id", None) and str(row.get("at") or "")[:10] == today.isoformat()


def _order_block(order: Any, sd: dict, row: dict) -> Optional[UndoError]:
    """주문만 보고 아는 막힘(추가 조회 없음 — 목록 화면도 쓴다)."""
    stage, after = read_main_stage(order), row.get("stage_after")
    same_visit = row.get("stage_before") == after and stage in _VISIT_STAGES and after in _VISIT_STAGES
    if stage != after and not same_visit:
        return UndoError("STAGE_MOVED", "그 뒤에 주문 단계가 바뀌어 취소할 수 없습니다. 사무실에 말씀해 주세요.")
    if _as_cycle_count(sd) != row.get("as_count"):
        return UndoError("AS_CHANGED", "그 뒤에 접수한 AS가 있어 취소할 수 없습니다. AS 접수부터 취소해 주세요.")
    if _remake_id(sd) != row.get("remake_id"):
        return UndoError("REMAKE_CHANGED", "그 뒤에 접수한 재시공이 있어 취소할 수 없습니다. 재시공 접수부터 취소해 주세요.")
    if row["action"] in _AS_ACTIONS:
        cycle = current_cycle(sd) or {}
        if str(cycle.get("cycle_id")) != row.get("cycle_id") or cycle_status(cycle) != AS_RECEIVED:
            return UndoError("AS_STARTED", "이미 처리를 시작한 AS라서 접수를 취소할 수 없습니다.")
        if open_drawing_round_blocks(sd, str(row.get("cycle_id"))):
            return UndoError("AS_DRAWING_OPEN", "도면팀에 부탁한 AS 도면이 남아 있어 접수를 취소할 수 없습니다.")
    return None


def _finishes(row: dict) -> bool:
    """시공을 끝낸 기록인가(정산 달을 보는 것)."""
    return row["action"] in (COMPLETE, VISIT) or bool(row.get("closed"))


def _db_block(db: Any, order: Any, sd: dict, row: dict) -> Optional[UndoError]:
    """DB 를 봐야 아는 막힘 — 새 방문 · 받은 팀의 일 · 정산 마감."""
    current = _current_attempt(db, order.id)
    if row["action"] == START:
        if current is None or current.id != row.get("attempt_id"):
            return UndoError("VISIT_CHANGED", "그 뒤에 다른 방문 기록이 생겨 취소할 수 없습니다.")
    elif current is not None and (row["action"] not in _AS_ACTIONS or row.get("closed")):
        return UndoError("VISIT_CHANGED", "그 뒤에 새로 시공을 시작해서 취소할 수 없습니다. 시공 시작부터 취소해 주세요.")
    if row["action"] == FAIL and row.get("stage_before") != row.get("stage_after"):
        kinds = db.query(OrderEvent.event_type).filter(
            OrderEvent.order_id == order.id, OrderEvent.id > int(row.get("event_id") or 0)).distinct()
        if any(str(kind or "").startswith(_RECEIVER_EVENTS) for (kind,) in kinds):
            return UndoError("RECEIVER_STARTED", "다음 팀이 이미 일을 시작해서 취소할 수 없습니다. 사무실에 말씀해 주세요.")
    if _finishes(row):
        months = {str(row.get("day") or "")[:7]}
        if row["action"] != VISIT:
            dates = re.findall(r"\d{4}-\d{2}-\d{2}", str(_get(sd, ("schedule", "construction", "date"))[1] or ""))
            months.update(d[:7] for d in dates[-1:])
        if any(is_month_closed(db, month) for month in months if month):
            return UndoError("MONTH_CLOSED", "그 달 정산이 마감돼서 취소할 수 없습니다. 회계팀에 말씀해 주세요.")
    return None


def undo_view(order: Any, user: Any, today: date) -> Optional[dict[str, str]]:
    """화면에 그릴 취소 단추 ``{id, action, label}``. 지금 이 사람이 취소할 것이 없으면 None(추가 조회 없음)."""
    sd = _sd(order)
    row = _top(sd)
    if row is None or not _may_undo(row, user, today) or _order_block(order, sd, row) is not None:
        return None
    return {"id": str(row["id"]), "action": row["action"], "label": LABELS[row["action"]]}


# --------------------------------------------------------------------------- #
# 되돌리기
# --------------------------------------------------------------------------- #
def _restore_attempt(db: Any, row: dict, before: dict) -> None:
    attempt_id = row.get("attempt_id")
    attempt = db.get(OrderConstructionAttempt, attempt_id) if attempt_id else None
    if attempt is None:
        return
    if before.get("attempt_id") != attempt_id:   # 그 단추가 새로 만든 줄 — 없던 일로(이벤트는 남는다).
        db.delete(attempt)
        db.flush()
        return
    attempt.evidence = {"before": [], "after": []}   # 열린 방문은 빈 칸 — 사진은 construction.evidence 에 되살아난다
    attempt.status, attempt.is_current = "IN_PROGRESS", True
    for name in ("completed_at", "completed_by", "completion_note", "fail_reason", "fail_detail"):
        setattr(attempt, name, None)
    db.flush()


def _restore_values(sd: dict, row: dict, before: dict) -> None:
    keep_photos = row["action"] == START and _has_evidence(sd)
    for path in _PATHS:
        key = ".".join(path)
        if keep_photos and path == ("construction", "evidence"):
            continue
        old, left = (before.get("values") or {}).get(key), (row.get("after") or {}).get(key)
        if old is not None and _get(sd, path) == left:
            _put(sd, path, old)
    if keep_photos:
        sd["construction"][KEEP_EVIDENCE] = True
    marked = set(row.get("marked") or [])
    if marked:
        sd[DONE_KEY] = {uid: value for uid, value in done_map(sd).items() if uid not in marked}
    if row["action"] == FAIL:
        history = sd.get("construction_fail_history") or []
        if len(history) > int(before.get("fail_count") or 0):
            history.pop(int(before.get("fail_count") or 0))
            sd["construction_fail_history"] = history


def _reopen_remake(sd: dict, before: dict) -> None:
    """완료가 닫은 재시공 건을 닫기 전 상태로."""
    info = before.get("remake")
    if not info or _remake_id(sd):
        return
    for cycle in (sd.get("remake") or {}).get("cycles") or []:
        if isinstance(cycle, dict) and str(cycle.get("cycle_id")) == info["id"]:
            trs = cycle.get("transitions") or []
            if trs and trs[-1].get("command") == "REMAKE_CLOSE":
                trs.pop()
                cycle["status"] = info["status"]
                cycle.pop("closed_at", None)


def undo_last(db: Any, *, order_id: int, user: Any, undo_id: str, today: date, scope_hash: str,
              request_hash: str, idempotency_key: Optional[str] = None) -> dict[str, Any]:
    """맨 뒤 기록 하나를 되돌린다(커밋은 부르는 쪽).

    Returns:
        ``{action, label, stage, cycle_id, done_told, replayed}``. ``cycle_id`` 는 취소한 AS 건(없으면 None),
        ``done_told`` 는 처음 누를 때 시공 완료 알림이 나갔나.

    Raises:
        UndoError: 취소할 것이 없음 · 권한 없음 · 그사이 바뀜(화면에 까닭을 보인다).
    """
    done: dict[str, Any] = {"replayed": True}
    uid = getattr(user, "id", None)

    def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        order = orders[0]
        sd = copy.deepcopy(_sd(order))
        row = _top(sd)
        if row is None or str(row.get("id")) != undo_id:
            raise UndoError("UNDO_STALE", "이미 취소했거나 그 뒤에 다른 처리가 있었습니다. 화면을 새로 고쳐 주세요.")
        if not _may_undo(row, user, today):
            raise UndoError("UNDO_FORBIDDEN", "누른 분이 그날에만 취소할 수 있습니다. 사무실에 말씀해 주세요.", 403)
        block = _order_block(order, sd, row) or _db_block(sess, order, sd, row)
        if block is not None:
            raise block
        before = row.get("before") or {}
        construction = sd["construction"]
        rows = construction["undo"]
        at = next(i for i, r in enumerate(rows) if isinstance(r, dict) and r.get("id") == row["id"])
        construction["undo"] = rows[:at]
        if row["action"] not in _AS_ACTIONS or row.get("closed"):
            _restore_attempt(sess, row, before)
            _restore_values(sd, row, before)
            _reopen_remake(sd, before)
        workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
        history = workflow.get("history") if isinstance(workflow.get("history"), list) else []
        moved = row.get("stage_before") != row.get("stage_after")
        history.append({"stage": row.get("stage_before") if moved else read_main_stage(order),
                        "updated_at": now_utc_naive().isoformat(),
                        "updated_by": getattr(user, "name", None) or "Unknown", "note": LABELS[row["action"]]})
        workflow["history"] = history
        sd["workflow"] = workflow
        order.structured_data = sd
        flag_modified(order, "structured_data")
        reproject(order)
        sync_erp_flat_columns(order, sd)
        sess.add(OrderEvent(
            order_id=order.id, event_type=EVENT_CONSTRUCTION_UNDONE,
            payload={"action": row["action"], "undo_id": row["id"], "attempt_id": row.get("attempt_id"),
                     "from": row.get("stage_after"), "to": row.get("stage_before"),
                     "closed": bool(row.get("closed"))},
            created_by_user_id=uid))
        sess.flush()
        done.update(replayed=False, row=row, moved=moved)
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    execute_order_mutation(
        db, actor_user_id=uid, policy_id=POLICY_CONSTRUCTION_UNDO, order_ids=[order_id],
        scope_hash=scope_hash, request_hash=request_hash, mutation=_mutate, idempotency_key=idempotency_key)
    if done["replayed"]:
        return done
    row = done.pop("row")
    before = row.get("before") or {}
    label = LABELS[row["action"]]
    common = dict(order_id=order_id, actor_user_id=uid, scope_hash=scope_hash, request_hash=request_hash)
    if row["action"] in _AS_ACTIONS:
        cancel_as_cycle(db, reason="잘못 접수해서 취소", actor_name=getattr(user, "name", None) or "",
                        cycle_id=row["cycle_id"], **common)
        db.flush()
    if done.pop("moved"):
        transition_order(db, command_id="CONSTRUCTION_UNDO", expected_from=row["stage_after"],
                         target_value=row["stage_before"], reason=label,
                         source_screen="erp_construction_dashboard", **common)
        db.flush()
    logistics = before.get("logistics") or "NONE"
    order = db.get(Order, order_id)
    if logistics != "NONE" and _finishes(row) and row["action"] != VISIT and read_logistics(order) == "NONE":
        transition_order(db, command_id="SET_LOGISTICS_STATUS", expected_from="NONE", target_value=logistics,
                         **common)
        db.flush()
    done.update(action=row["action"], label=label, stage=read_main_stage(order),
                cycle_id=row.get("cycle_id") if row["action"] in _AS_ACTIONS else None,
                done_told=row["action"] == COMPLETE and not row.get("closed"))
    return done


__all__ = [
    "AS_AGAIN", "AS_REGISTER", "COMPLETE", "EVENT_CONSTRUCTION_UNDONE", "FAIL", "LABELS", "START", "VISIT",
    "UndoError", "as_register_hook", "capture", "record", "start_evidence", "undo_last", "undo_view",
]
