"""영업 한 사람의 할 일과 일정을 모은다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.my_tasks.schemas import Counts, MyTasks
from foms.areas.my_tasks.service.as_drawings import as_drawings
from foms.areas.my_tasks.service.confirms import confirms
from foms.areas.my_tasks.service.gather import gather
from foms.areas.my_tasks.service.payments import payments, unpaid, unpaid_after
from foms.areas.my_tasks.service.schedule import overdue, schedule
from foms.areas.my_tasks.service.undated import undated, unplanned
from foms.areas.my_tasks.service.unowned import unowned
from foms.areas.my_tasks.service.waiting import waiting

__all__ = ["my_tasks"]


def my_tasks(db: Session | scoped_session, user: Any, now: datetime.datetime) -> MyTasks:
    """'내 할 일' 창에 담을 것을 모은다.

    Args:
        now: 지금 시각(한국 시각). 며칠째인지와 '방금'을 이 시각으로 가른다.
    """
    got = gather(db, user, now)
    left = unpaid(got)
    drawn, asked, owed = as_drawings(got), confirms(db, got), payments(got, left)
    passed, planned = overdue(got, left), schedule(got, drawn, left)
    risky = {row["id"] for row in (*passed, *planned) if any(tone == "risk" for tone, _ in row["tags"])}
    return MyTasks(
        today=got.today.isoformat(),
        counts=Counts(
            todo=len(drawn) + len(asked) + len(owed),
            late=sum(row["late"] for row in asked),
            risky=len(risky),
        ),
        as_drawings=drawn,
        confirms=asked,
        payments=owed,
        waiting=waiting(got),
        overdue=passed,
        unpaid_after=unpaid_after(got, left),
        schedule=planned,
        undated=undated(got),
        unplanned=unplanned(got),
        unowned=unowned(db, user, got.today),
    )
