"""입력 줄을 DB 에서 읽는다."""

from __future__ import annotations

from datetime import date
from typing import Any

from foms.areas.crew_pay.schemas.month_kinds import ADVANCE_KIND
from models import InstallerPayEntry


def read_advances(db: Any, first: date, last: date) -> list:
    return (db.query(InstallerPayEntry)
            .filter(InstallerPayEntry.kind == ADVANCE_KIND, InstallerPayEntry.voided_at.is_(None),
                    InstallerPayEntry.work_date >= first, InstallerPayEntry.work_date <= last)
            .order_by(InstallerPayEntry.work_date, InstallerPayEntry.id).all())
