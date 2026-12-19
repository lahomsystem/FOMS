"""설치 시공비 — 가불 쓰기 안전 검사(설계서 ``docs/specs/2026-12-19-installer-pay-phone-dashboard_SPEC.md`` §3.8).

가불은 그 달 받을 돈에서 빠지고 남은 것은 다음 달로 넘어간다. 그래서 두 가지를 막는다.

- 드린 날이 오늘(KST)보다 뒤인 가불은 적을 수 없다(400).
- 그 달보다 뒤 달 가운데 이미 마감한 달이 있으면 가불을 적거나 지울 수 없다(409). 굳은 마감 기록에는 새 넘김이 반영되지 않기 때문이다.

:mod:`entries` 가 부른다. 막을 까닭이 있으면 ``(글, HTTP 코드)`` 를, 괜찮으면 ``None`` 을 돌려준다(:mod:`entry_guards` 와 같은 꼴).
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from foms.services.installer_pay.statements import CLOSED_STATUSES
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
