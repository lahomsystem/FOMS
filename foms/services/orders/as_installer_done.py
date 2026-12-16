"""기사님이 AS 방문 카드에서 직접 끝낸 AS 건의 표시(순수 함수).

그 건(cycle)에 ``installer_done_log_id`` 를 적어 두고, 완료가 풀리면(``reopen_as_cycle``)
함께 지운다. 기록 종류만 보고 판단하면 사무실이 완료일을 비웠다가 다시 넣을 때 옛 기사
기록이 잘못 뜨기 때문이다. sd 를 바꾸는 호출부는 deepcopy → 수정 → 재대입 →
flag_modified 규약을 지킨다(여기서는 받은 sd dict 만 고친다).
"""
from __future__ import annotations

from typing import Any

from foms.services.erp_permissions import can_edit_erp
from foms.services.orders.as_cycle_service import AS_COMPLETED, current_cycle, cycle_status

INSTALLER_DONE_KEY = "installer_done_log_id"


def mark_installer_done(sd: dict, entry_id: str) -> None:
    """지금 건(current_cycle)에 기사 완료 줄 id 를 적는다. 건이 없으면 아무것도 안 한다."""
    cycle = current_cycle(sd)
    if cycle is not None and entry_id:
        cycle[INSTALLER_DONE_KEY] = entry_id


def installer_done_entry(sd: dict, cycle: dict | None = None) -> dict | None:
    """그 건이 COMPLETED 이고 열쇠가 가리키는 지워지지 않은 completion 줄. 아니면 None."""
    cycle = cycle if cycle is not None else current_cycle(sd)
    if not isinstance(cycle, dict) or cycle_status(cycle) != AS_COMPLETED:
        return None
    key = cycle.get(INSTALLER_DONE_KEY)
    if not key:
        return None
    entries = ((sd or {}).get("shipment") or {}).get("as_log")
    if not isinstance(entries, list):
        return None
    return next((
        e for e in entries
        if isinstance(e, dict) and e.get("id") == key
        and e.get("type") == "completion" and e.get("deleted") is not True), None)


def can_modify_installer_done(sd: dict, user: Any, today: str) -> bool:
    """당일(KST) 안에 쓴 사람 본인 또는 사무 권한이면 고치기 · 취소 가능."""
    cycle = current_cycle(sd)
    entry = installer_done_entry(sd, cycle)
    if entry is None or not cycle or cycle.get("completed_date") != today:
        return False
    user_id = getattr(user, "id", None)
    if user_id is not None and entry.get("by_id") == user_id:
        return True
    return bool(can_edit_erp(user))
