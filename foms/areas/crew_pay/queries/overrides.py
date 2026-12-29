"""살아 있는 고침 줄을 DB 에서 읽는다."""

from __future__ import annotations

import calendar
from datetime import date
from typing import Any

from models import InstallerPayEntry


def _live_overrides(db, values: dict[str, Any], keys: list[str]) -> dict[str, int]:
    """묶음 사람들의 살아 있는 그 품목 직접 고침 → ``{기사 열쇠: 입력 번호}``."""
    E = InstallerPayEntry
    rows = (db.query(E.id, E.worker_key)
            .filter(E.kind == "OVERRIDE", E.override_target == "ITEM", E.voided_at.is_(None),
                    E.work_date == values["work_date"], E.order_id == values["order_id"],
                    E.item_ref == values["item_ref"], E.worker_key.in_(keys))
            .all())
    return {str(r.worker_key): int(r.id) for r in rows}


def overrides_of_month(db: Any, month: str) -> list[InstallerPayEntry]:
    """그 달의 살아 있는 고침 입력(품목 · 운임 · 채움). 먼저 넣은 것부터."""
    year, mon = int(month[:4]), int(month[5:7])
    return (db.query(InstallerPayEntry)
            .filter(InstallerPayEntry.kind == "OVERRIDE", InstallerPayEntry.voided_at.is_(None),
                    InstallerPayEntry.work_date >= date(year, mon, 1),
                    InstallerPayEntry.work_date <= date(year, mon, calendar.monthrange(year, mon)[1]))
            .order_by(InstallerPayEntry.id).all())
