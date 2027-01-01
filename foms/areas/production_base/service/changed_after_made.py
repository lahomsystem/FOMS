"""제작을 마친 뒤에 바뀐 도면을 찾는다. 작업 시트가 이미 읽은 주문 문서와 작업 표시만 본다. 조회하지 않는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service.change_entry_time import parse_entry_time
from foms.areas.production_base.service.date_groups import DATE_DONE_KEY, DateGroup
from foms.areas.production_base.service.part_constants import WORK_PART_KEYS
from foms.areas.production_base.service.part_progress import mark_finished, marks_by_part
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.drawing_confirm_partial import file_item_uids

_TRANSFER = "TRANSFER"
#: 제작을 마치고 넘어간 단계.
_MADE_STAGES = frozenset({"CONSTRUCTION", "시공"})


def _utc(raw: Any) -> Optional[datetime.datetime]:
    """기록에 적힌 때(시간대가 없는 UTC). 읽을 수 없으면 None."""
    try:
        when = datetime.datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return None
    return when.astimezone(datetime.timezone.utc).replace(tzinfo=None) if when.tzinfo else when


def _dicts(rows: Any) -> list[dict[str, Any]]:
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _keys(files: Any) -> set[str]:
    return {str(entry.get("key") or "") for entry in _dicts(files)} - {""}


def _finished_at(rows: dict[str, dict[str, Any]], key: str) -> Optional[datetime.datetime]:
    """그 도면의 모든 공정이 끝난 때. 하나라도 남았거나 때를 모르면 None."""
    marks = [rows.get(part, {}).get(key) for part in WORK_PART_KEYS]
    if not all(mark_finished(part, getattr(mark, "state", None)) for part, mark in zip(WORK_PART_KEYS, marks, strict=True)):
        return None
    return max((at for mark in marks if (at := getattr(mark, "done_at", None) or getattr(mark, "updated_at", None))), default=None)


def _arrival(sd: dict[str, Any], key: str) -> Optional[tuple[datetime.datetime, list[dict[str, Any]]]]:
    """앞 도면을 바꾸며 들어온 도면이면 (들어온 때, 그 앞 도면들). 처음 보낸 도면은 None."""
    entry = next((row for row in _dicts(sd.get("drawing_transfer_history"))
                  if str(row.get("action") or "").strip().upper() == _TRANSFER and key in _keys(row.get("files"))), None)
    before = _dicts(entry.get("previous_current_files")) if entry else []
    when = parse_entry_time(entry) if before and key not in _keys(before) else None
    return (when, before) if when else None


def _was_over(sd: dict[str, Any], when: datetime.datetime) -> bool:
    """그때 이미 [제작 완료]를 거친 주문이었는지. 그 뒤에 다시 완료했으면 새 도면으로 만든 것이라 거짓이다."""
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    rows = [(at, row.get("stage")) for row in _dicts(workflow.get("history")) if (at := _utc(row.get("updated_at")))]
    past = [stage for at, stage in rows if at <= when]
    return bool(past) and past[-1] in _MADE_STAGES and not any(at > when and stage in _MADE_STAGES for at, stage in rows)


def _day_over(sd: dict[str, Any], day: str, when: datetime.datetime) -> bool:
    """그때 이미 그날 제품의 제작 완료를 눌렀는지."""
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    table = production.get(DATE_DONE_KEY)
    entry = table.get(day) if isinstance(table, dict) else None
    at = _utc(entry.get("at")) if isinstance(entry, dict) else None
    return at is not None and at <= when


def _same_product(sd: dict[str, Any], old: dict[str, Any], new: dict[str, Any]) -> bool:
    return bool(set(file_item_uids(sd, old)) & set(file_item_uids(sd, new))) or bool(new.get("sheet_id") and old.get("sheet_id") == new.get("sheet_id"))


def changed_after_made(sd: dict[str, Any], marks: Iterable[Any], groups: list[DateGroup]) -> dict[str, datetime.datetime]:
    """제작을 마친 뒤에 들어와 아직 새로 만들지 않은 도면. key 마다 들어온 때를 준다.

    마쳤다는 근거는 셋 가운데 하나다. 주문의 [제작 완료], 그날 제품의 제작 완료, 바뀌기 앞 도면의 공정이 모두 끝난 표시.
    """
    rows = marks_by_part(marks)
    found: dict[str, datetime.datetime] = {}
    for entry in resolve_final_drawing_files(sd):
        key = entry["key"]
        came = _arrival(sd, key)
        if came is None or _finished_at(rows, key) is not None:
            continue
        when, before = came
        ends = [_finished_at(rows, str(old.get("key") or "")) for old in before if _same_product(sd, old, entry)]
        if (_was_over(sd, when) or any(_day_over(sd, group.day, when) for group in groups if key in group.need_keys)
                or any(at is not None and at <= when for at in ends)):
            found[key] = when
    return found
