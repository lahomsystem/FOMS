"""기사님 폰 — 회계팀이 직접 고친 금액에 고친 내역(원래 금액 · 까닭)을 붙인다.

일 마감한 날의 굳힌 내역과 마감 사본에는 까닭이 없어서, 그 달의 살아 있는 고침 입력(``OVERRIDE``)을 읽어 줄에 맞춘다.
마감한 날은 입력을 고칠 수 없으니 지금 살아 있는 입력이 곧 마감 때의 입력이다. 고친 직원 이름은 붙이지 않는다.
"""
from __future__ import annotations

import calendar
from datetime import date
from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.classify import match_key
from models import InstallerPayEntry

_DAY_TARGETS = (("FREIGHT", "freight"), ("FILL", "fill"))


def _my_overrides(db: Any, month: str, mine: frozenset[str]) -> list[InstallerPayEntry]:
    year, mon = int(month[:4]), int(month[5:7])
    rows = (db.query(InstallerPayEntry)
            .filter(InstallerPayEntry.kind == "OVERRIDE", InstallerPayEntry.voided_at.is_(None),
                    InstallerPayEntry.work_date >= date(year, mon, 1),
                    InstallerPayEntry.work_date <= date(year, mon, calendar.monthrange(year, mon)[1]))
            .order_by(InstallerPayEntry.id).all())
    return [e for e in rows if match_key(e.worker_key) in mine or match_key(e.worker_name) in mine]


def _edit(entry: Any, before: Any, after: Any) -> dict[str, Any]:
    return {"before": before, "after": after, "reason": (entry.reason or "").strip()}


def _same_item(entry: Any, line: Mapping[str, Any]) -> bool:
    """입력 번호가 없는 굳힌 줄은 주문 · 품목 이름 · 고친 금액(자수만 고쳤으면 빈칸)으로 맞춘다."""
    if line.get("override_entry_id") is not None:
        return entry.id == line["override_entry_id"]
    return (entry.order_id == line.get("order_id") and entry.amount in (None, line.get("amount"))
            and (entry.snapshot or {}).get("item_name") == line.get("item_name"))


def _line_with_edit(line: Any, items: list[Any]) -> Any:
    if not isinstance(line, Mapping) or not (line.get("overridden") or line.get("units_overridden")):
        return line
    entry = next((e for e in items if _same_item(e, line)), None)
    if entry is None:
        return line
    items.remove(entry)   # 이름 · 금액이 같은 줄이 둘이면 하나씩 나눠 붙인다
    return {**line, "edit": _edit(entry, line.get("auto_amount", entry.auto_amount), line.get("amount"))}


def _day_with_edits(day: Mapping[str, Any], entries: Iterable[Any]) -> dict[str, Any]:
    entries = list(entries)
    items = [e for e in entries if e.override_target == "ITEM"]
    out = {**day, "lines": [_line_with_edit(ln, items) for ln in day.get("lines") or []]}
    for target, name in _DAY_TARGETS:
        entry = next((e for e in entries if e.override_target == target), None)
        if entry is not None and day.get(f"{name}_overridden", True):
            out[f"{name}_edit"] = _edit(entry, day.get(f"{name}_auto", entry.auto_amount), day.get(name))
    return out


def attach_edits(db: Any, month: str, person: Optional[Mapping[str, Any]],
                 keys: Optional[frozenset[str]]) -> Optional[dict[str, Any]]:
    """고친 품목 줄에 ``edit``, 고친 운임 · 채움이 있는 날에 ``freight_edit`` · ``fill_edit`` 를 붙인 새 사람 사전.

    칸 꼴은 ``{"before": 자동 금액 또는 None, "after": 고친 금액, "reason": 까닭}`` 이다. 받은 사전은 고치지 않는다.
    """
    if person is None:
        return None
    named = {match_key(person.get(k)) for k in ("worker", "worker_key") if person.get(k)}
    entries = _my_overrides(db, month, frozenset(named | (keys or frozenset())))
    if not entries:
        return dict(person)
    by_day: dict[str, list[Any]] = {}
    for entry in entries:
        by_day.setdefault(entry.work_date.isoformat(), []).append(entry)
    days = [_day_with_edits(d, by_day[str(d.get("day"))]) if isinstance(d, Mapping) and str(d.get("day")) in by_day else d
            for d in person.get("days") or []]
    return {**person, "days": days}
