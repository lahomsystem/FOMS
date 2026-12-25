"""한 해의 마감 명세를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any

from models import InstallerPayStatement


def _statements_by_month(db: Any, months: list[str]) -> dict[str, list]:
    rows = db.query(InstallerPayStatement).filter(InstallerPayStatement.month.in_(months)).all()
    out: dict[str, list] = {}
    for row in rows:
        out.setdefault(row.month, []).append(row)
    return out
