"""며칠째인지 센다. 받는 시각은 모두 UTC 이고, 모르면 `None` 이다."""

from __future__ import annotations

import datetime
from typing import NamedTuple

from foms.core.clock import format_datetime_kst

__all__ = ["Age", "age_of", "begun", "kst_text", "server_moment"]

_JUST_NOW = datetime.timedelta(hours=1)


class Age(NamedTuple):
    """며칠째인지(주말도 센다)와 한 시간이 안 됐는지."""

    days: int | None
    just_now: bool


def age_of(moment: datetime.datetime | None, now: datetime.datetime) -> Age:
    """`now`(한국 시각)까지 며칠째인지. 자정을 넘기면 하루다."""
    if moment is None:
        return Age(None, False)
    days = (now.date() - moment.astimezone(now.tzinfo).date()).days
    passed = now - moment
    return Age(max(days, 0), datetime.timedelta(0) <= passed < _JUST_NOW)


def begun(moment: datetime.datetime | None) -> float:
    """먼저 시작한 것부터 세울 때 쓰는 값. 시각을 모르는 것이 가장 앞이다."""
    return float("-inf") if moment is None else moment.timestamp()


def kst_text(moment: datetime.datetime | None) -> str:
    """화면에 주는 한국 시각 `YYYY-MM-DDTHH:MM`. 모르면 빈 글이다."""
    return format_datetime_kst(moment, "%Y-%m-%dT%H:%M") or ""


def server_moment(text: object) -> datetime.datetime | None:
    """서버 시간대로 적힌 글을 읽는다. 도면 확인 시각은 다른 이력과 달리 UTC 가 아니라 서버 시각으로 남는다."""
    try:
        return datetime.datetime.fromisoformat(str(text)).astimezone(datetime.UTC)
    except ValueError:
        return None
