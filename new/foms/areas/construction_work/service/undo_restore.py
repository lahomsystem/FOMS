"""취소할 때 방문 기록과 주문 문서의 칸을 누르기 전으로 되돌린다."""

from typing import Any

from foms.areas.construction_work.schemas.undo import FAIL, KEEP_EVIDENCE, PATHS, START
from foms.areas.construction_work.service.undo_values import has_evidence, read_value, remake_id, write_value
from foms.services.orders.item_construction_done import DONE_KEY, done_map
from models import OrderConstructionAttempt


def restore_attempt(db: Any, row: dict, before: dict) -> None:
    """처리가 새로 만든 방문 기록은 지우고, 닫은 방문 기록은 다시 연다."""
    attempt_id = row.get("attempt_id")
    attempt = db.get(OrderConstructionAttempt, attempt_id) if attempt_id else None
    if attempt is None:
        return
    if before.get("attempt_id") != attempt_id:   # 그 처리가 새로 만든 방문이라 지운다. 이벤트는 남는다.
        db.delete(attempt)
        db.flush()
        return
    attempt.evidence = {"before": [], "after": []}   # 열린 방문의 사진은 주문 문서에 둔다
    attempt.status, attempt.is_current = "IN_PROGRESS", True
    for name in ("completed_at", "completed_by", "completion_note", "fail_reason", "fail_detail"):
        setattr(attempt, name, None)
    db.flush()


def restore_values(sd: dict, row: dict, before: dict) -> None:
    """처리가 바꾼 칸을 앞 값으로 돌린다. 그사이 다른 사람이 바꾼 칸은 그대로 둔다."""
    keep_photos = row["action"] == START and has_evidence(sd)
    for path in PATHS:
        key = ".".join(path)
        if keep_photos and path == ("construction", "evidence"):
            continue
        old, left = (before.get("values") or {}).get(key), (row.get("after") or {}).get(key)
        if old is not None and read_value(sd, path) == left:
            write_value(sd, path, old)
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


def reopen_remake(sd: dict, before: dict) -> None:
    """시공 완료가 닫은 재시공 건을 닫기 전 상태로 되돌린다."""
    info = before.get("remake")
    if not info or remake_id(sd):
        return
    for cycle in (sd.get("remake") or {}).get("cycles") or []:
        if isinstance(cycle, dict) and str(cycle.get("cycle_id")) == info["id"]:
            trs = cycle.get("transitions") or []
            if trs and trs[-1].get("command") == "REMAKE_CLOSE":
                trs.pop()
                cycle["status"] = info["status"]
                cycle.pop("closed_at", None)
