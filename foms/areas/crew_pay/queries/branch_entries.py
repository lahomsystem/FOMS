"""지사 실측비 · 운영비용을 고친 기록을 잠가서 읽는다."""

from __future__ import annotations

from datetime import date
from typing import Any, Mapping, Optional

from models import InstallerPayEntry


def live_entry_locked(db: Any, values: Mapping[str, Any]) -> Optional[InstallerPayEntry]:
    """새 기록과 같은 자리(종류 · 날 · 기사님 · 주문)의 살아 있는 기록."""
    E = InstallerPayEntry
    return (db.query(E).filter(E.kind == values["kind"], E.voided_at.is_(None), E.work_date == values["work_date"],
                               E.worker_key == values["worker_key"], E.order_id == values["order_id"])
            .with_for_update().first())


def live_month_fee_locked(db: Any, kind: str, first: date, worker_key: str) -> Optional[InstallerPayEntry]:
    """그 달 운영비용을 '이 달만' 고친 살아 있는 기록."""
    E = InstallerPayEntry
    return (db.query(E).filter(E.kind == kind, E.voided_at.is_(None), E.work_date == first,
                               E.worker_key == worker_key).with_for_update().first())


def entry_locked(db: Any, entry_id: int) -> Optional[InstallerPayEntry]:
    """번호로 찾은 기록 한 줄."""
    return db.query(InstallerPayEntry).filter(InstallerPayEntry.id == int(entry_id)).with_for_update().first()
