"""도면 이력의 기록 시각을 읽고, 기준 시각보다 앞인지 견준다."""

from __future__ import annotations

import datetime
from typing import Any

_DRAWING_TS_FMT = "%Y-%m-%d %H:%M:%S"


def parse_entry_time(entry: Any) -> datetime.datetime | None:
    """도면 이력 한 줄의 기록 시각(시간대 없는 UTC, 초까지만). 읽을 수 없으면 None.

    도면 전달은 ``transferred_at``, 수정 요청은 ``at`` 에 ``'%Y-%m-%d %H:%M:%S'`` 꼴로 적혀 있다.
    """
    if not isinstance(entry, dict):
        return None
    raw = entry.get("at") or entry.get("transferred_at")
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return datetime.datetime.strptime(raw.strip()[:19], _DRAWING_TS_FMT)
    except ValueError:
        return None


def before_second(ts: datetime.datetime, window: datetime.datetime | None) -> bool:
    """초까지만 적힌 ``ts`` 가 ``window`` 보다 **확실히** 앞인지. 같은 초는 뒤로 본다.

    ``window`` 가 None 이면 기준이 없으니 앞이 아니다.
    """
    return window is not None and ts < window.replace(microsecond=0)
