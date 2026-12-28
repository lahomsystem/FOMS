"""두 분이 체크해 확인 완료한 줄은 고치지 못하게 막는다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Mapping, Optional

from foms.areas.crew_pay.service.line_tick_view import attach_ticks, lines_of_entry
from foms.areas.crew_pay.service.month_view import month_view
from foms.areas.crew_pay.service.tick_marks import KIND_TICK, second_of
from models import InstallerPayEntry

_LOCKED = ("{worker} 님의 '{item}' 줄은 두 분이 체크해 확인 완료한 줄이라 고칠 수 없습니다. "
           "고치려면 그 줄의 [확인 풀기]를 먼저 눌러 주세요.")
_ITEM_KINDS = ("WORKER", "CATEGORY", "DISMISS")
_COLUMNS = ("kind", "override_target", "work_date", "worker_key", "worker_name", "order_id", "item_ref")


def _may_touch(tick: InstallerPayEntry, change: Any) -> bool:
    """이 입력이 그 체크한 줄에 걸릴 수 있는지. 하루 값과 추가 금액은 어느 줄에 붙는지 아직 모른다."""
    same_item = (tick.order_id, str(tick.item_ref)) == (change.order_id, str(change.item_ref))
    if change.kind in _ITEM_KINDS:
        return same_item
    if tick.worker_key != change.worker_key:
        return False
    return same_item or change.kind == "EXTRA" or change.override_target in ("FILL", "FREIGHT")


def locked_message(db: Any, change: Any, settings: Optional[Mapping[str, Any]]) -> Optional[str]:
    """줄 입력(칸 사전이나 저장된 행)이 확인 완료한 줄을 바꾸면 거절할 글. 괜찮으면 None.

    체크한 뒤 주문이 바뀌어 저절로 풀린 줄은 잠긴 것이 아니다. 그래서 걸릴 만한 체크가 있을 때만 달 자료를 셈해 화면과 같게 본다.
    """
    if isinstance(change, Mapping):
        change = SimpleNamespace(**{name: change.get(name) for name in _COLUMNS}, voided_at=None)
    if change.kind not in ("OVERRIDE", "EXTRA", *_ITEM_KINDS):
        return None
    ticks = (db.query(InstallerPayEntry)
             .filter(InstallerPayEntry.kind == KIND_TICK, InstallerPayEntry.voided_at.is_(None),
                     InstallerPayEntry.work_date == change.work_date).all())
    if not any(second_of(tick) and _may_touch(tick, change) for tick in ticks):
        return None
    day = change.work_date.isoformat()
    people = month_view(db, day[:7], day=day).get("people")
    attach_ticks(db, day[:7], people, settings)
    for person, line in lines_of_entry(people, change, settings):
        if (line.get("tick") or {}).get("done"):
            return _LOCKED.format(worker=person.get("worker") or "", item=line.get("item_name") or "품목")
    return None
