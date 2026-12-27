"""취소할 처리를 고르고, 이 사람이 지금 취소해도 되는지 본다."""

import re
from datetime import date
from typing import Any, Optional

from foms.areas.construction_work.queries.attempts import current_attempt
from foms.areas.construction_work.queries.undo import event_types_after
from foms.areas.construction_work.schemas.undo import (
    AS_ACTIONS,
    COMPLETE,
    FAIL,
    LABELS,
    RECEIVER_EVENTS,
    START,
    VISIT,
    VISIT_STAGES,
    UndoError,
)
from foms.areas.construction_work.service.undo_values import as_cycle_count, doc_of, read_value, remake_id
from foms.services.erp_permissions import can_edit_erp
from foms.services.installer_pay.statements import is_month_closed
from foms.services.orders.as_cancel_policy import user_may_cancel_as
from foms.services.orders.as_cycle_cancel import open_drawing_round_blocks
from foms.services.orders.as_cycle_service import AS_RECEIVED, current_cycle, cycle_status
from foms.services.orders.state_axes import read_main_stage


def _cycle_alive(sd: dict, cycle_id: str) -> bool:
    """그 AS 접수가 취소되지 않고 남아 있는가."""
    cycles = (sd.get("as_lifecycle") or {}).get("cycles") or []
    return any(isinstance(c, dict) and str(c.get("cycle_id")) == cycle_id for c in cycles)


def _top_entry(sd: dict) -> Optional[dict]:
    """취소할 맨 뒤 기록(없으면 None).

    AS 접수가 다른 화면에서 이미 취소됐으면 그때 함께 닫은 시공 완료만 취소한다. 닫은 것도 없으면 그 앞 기록을 본다.
    """
    rows = (sd.get("construction") or {}).get("undo") if isinstance(sd.get("construction"), dict) else None
    for row in reversed(rows if isinstance(rows, list) else []):
        if not isinstance(row, dict) or row.get("action") not in LABELS:
            continue
        if row["action"] in AS_ACTIONS and not _cycle_alive(sd, str(row.get("cycle_id"))):
            if not row.get("closed"):
                continue
            return {**row, "action": COMPLETE, "as_count": int(row.get("as_count") or 1) - 1}
        return row
    return None


def _may_undo(row: dict, user: Any, today: date) -> bool:
    """누른 본인은 그날만, 사무실은 언제든 취소할 수 있다. AS 접수는 사무실도 AS 접수를 취소할 권한이 있어야 한다."""
    if user is None:
        return False
    if row["action"] in AS_ACTIONS:
        if user_may_cancel_as(user):
            return True
    elif can_edit_erp(user):
        return True
    return row.get("by_id") == getattr(user, "id", None) and str(row.get("at") or "")[:10] == today.isoformat()


def _order_block(order: Any, sd: dict, row: dict) -> Optional[UndoError]:
    """주문만 보고 아는 막힘. 목록 화면도 쓰므로 DB 를 더 읽지 않는다."""
    stage, after = read_main_stage(order), row.get("stage_after")
    same_visit = row.get("stage_before") == after and stage in VISIT_STAGES and after in VISIT_STAGES
    if stage != after and not same_visit:
        return UndoError("STAGE_MOVED", "그 뒤에 주문 단계가 바뀌어 취소할 수 없습니다. 사무실에 말씀해 주세요.")
    if as_cycle_count(sd) != row.get("as_count"):
        return UndoError("AS_CHANGED", "그 뒤에 접수한 AS가 있어 취소할 수 없습니다. AS 접수부터 취소해 주세요.")
    if remake_id(sd) != row.get("remake_id"):
        return UndoError("REMAKE_CHANGED", "그 뒤에 접수한 재시공이 있어 취소할 수 없습니다. 재시공 접수부터 취소해 주세요.")
    if row["action"] in AS_ACTIONS:
        cycle = current_cycle(sd) or {}
        if str(cycle.get("cycle_id")) != row.get("cycle_id") or cycle_status(cycle) != AS_RECEIVED:
            return UndoError("AS_STARTED", "이미 처리를 시작한 AS라서 접수를 취소할 수 없습니다.")
        if open_drawing_round_blocks(sd, str(row.get("cycle_id"))):
            return UndoError("AS_DRAWING_OPEN", "도면팀에 부탁한 AS 도면이 남아 있어 접수를 취소할 수 없습니다.")
    return None


def finishes(row: dict) -> bool:
    """시공을 끝낸 기록인가. 이런 기록은 그 달 정산이 마감됐는지도 본다."""
    return row["action"] in (COMPLETE, VISIT) or bool(row.get("closed"))


def _db_block(db: Any, order: Any, sd: dict, row: dict) -> Optional[UndoError]:
    """DB 를 봐야 아는 막힘. 새 방문이 생겼는지, 받은 팀이 일을 시작했는지, 정산이 마감됐는지 본다."""
    current = current_attempt(db, order.id)
    if row["action"] == START:
        if current is None or current.id != row.get("attempt_id"):
            return UndoError("VISIT_CHANGED", "그 뒤에 다른 방문 기록이 생겨 취소할 수 없습니다.")
    elif current is not None and (row["action"] not in AS_ACTIONS or row.get("closed")):
        return UndoError("VISIT_CHANGED", "그 뒤에 새로 시공을 시작해서 취소할 수 없습니다. 시공 시작부터 취소해 주세요.")
    if row["action"] == FAIL and row.get("stage_before") != row.get("stage_after"):
        kinds = event_types_after(db, order.id, int(row.get("event_id") or 0))
        if any(kind.startswith(RECEIVER_EVENTS) for kind in kinds):
            return UndoError("RECEIVER_STARTED", "다음 팀이 이미 일을 시작해서 취소할 수 없습니다. 사무실에 말씀해 주세요.")
    if finishes(row):
        months = {str(row.get("day") or "")[:7]}
        if row["action"] != VISIT:
            dates = re.findall(r"\d{4}-\d{2}-\d{2}", str(read_value(sd, ("schedule", "construction", "date"))[1] or ""))
            months.update(d[:7] for d in dates[-1:])
        if any(is_month_closed(db, month) for month in months if month):
            return UndoError("MONTH_CLOSED", "그 달 정산이 마감돼서 취소할 수 없습니다. 회계팀에 말씀해 주세요.")
    return None


def pick_entry(db: Any, order: Any, user: Any, undo_id: str, today: date) -> dict:
    """잠근 주문에서 `undo_id` 기록을 고른다. 권한과 막힘도 여기서 본다.

    Raises:
        UndoError: 취소할 것이 없거나, 권한이 없거나, 그사이 주문이 바뀌었다.
    """
    sd = doc_of(order)
    row = _top_entry(sd)
    if row is None or str(row.get("id")) != undo_id:
        raise UndoError("UNDO_STALE", "이미 취소했거나 그 뒤에 다른 처리가 있었습니다. 화면을 새로 고쳐 주세요.")
    if not _may_undo(row, user, today):
        raise UndoError("UNDO_FORBIDDEN", "누른 분이 그날에만 취소할 수 있습니다. 사무실에 말씀해 주세요.", 403)
    block = _order_block(order, sd, row) or _db_block(db, order, sd, row)
    if block is not None:
        raise block
    return row


def undo_view(order: Any, user: Any, today: date) -> Optional[dict[str, str]]:
    """화면에 그릴 취소 단추 ``{id, action, label}``. 이 사람이 지금 취소할 것이 없으면 None. DB 를 더 읽지 않는다."""
    sd = doc_of(order)
    row = _top_entry(sd)
    if row is None or not _may_undo(row, user, today) or _order_block(order, sd, row) is not None:
        return None
    return {"id": str(row["id"]), "action": row["action"], "label": LABELS[row["action"]]}
