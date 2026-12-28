"""한 달의 명세 줄을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from models import InstallerPayStatement


def statement_rows(db: Any, month: str, *, lock: bool = False) -> list[InstallerPayStatement]:
    query = db.query(InstallerPayStatement).filter(InstallerPayStatement.month == month)
    if lock:
        query = query.with_for_update()
    return query.order_by(InstallerPayStatement.id).all()
