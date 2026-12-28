"""살아 있는 고침 줄을 DB 에서 읽는다."""

from __future__ import annotations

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
