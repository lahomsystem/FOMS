"""AS 시공자가 끝냈다고 적은 기록을 읽는다."""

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
