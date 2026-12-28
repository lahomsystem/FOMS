"""가불을 넣을 수 없는 때를 가린다."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from foms.areas.crew_pay.schemas.month_kinds import CLOSED_STATUSES
from models import InstallerPayStatement

MSG_FUTURE = "앞날 가불은 적을 수 없습니다."
MSG_LATER_CLOSED = "뒤 달이 이미 마감돼서 이 달 가불은 고칠 수 없습니다."


def advance_block(db: Any, work_date: date, *, today: Optional[date] = None) -> Optional[tuple[str, int]]:
    """가불 쓰기를 막을 까닭. ``today`` 를 주면 앞날인지도 본다(지울 때는 주지 않는다)."""
    if today is not None and work_date > today:
        return MSG_FUTURE, 400
    later = (db.query(InstallerPayStatement.id)
             .filter(InstallerPayStatement.month > work_date.strftime("%Y-%m"),
                     InstallerPayStatement.status.in_(CLOSED_STATUSES))
             .first())
    return (MSG_LATER_CLOSED, 409) if later is not None else None
