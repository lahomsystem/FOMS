"""change_entry_time.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any

_DRAWING_TS_FMT = "%Y-%m-%d %H:%M:%S"


def parse_entry_time(entry: Any) -> datetime.datetime | None:
    """도면 이력 한 줄의 기록 시각(naive UTC, 초까지만).

    TRANSFER 는 ``transferred_at``, REQUEST_REVISION 은 ``at`` 키를 쓰며 둘 다 ``'%Y-%m-%d %H:%M:%S'`` 꼴이다(``now_utc_naive`` 기록).

    Args:
        entry: ``drawing_transfer_history`` 의 한 항목(dict 가 아니면 None).

    Returns:
        읽은 ``datetime`` 또는 읽을 수 없으면 ``None``.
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
    """초까지만 적힌 시각 ``ts`` 가 창 ``window`` 보다 **확실히** 앞인가 — 그 초가 창이 든 초보다 앞일 때만 참(같은 초 = 뒤).

    Args:
        ts: :func:`parse_entry_time` 이 읽은 시각(백만분의 1초 자리는 0).
        window: 창 시작(생산에 들어온 때 · 본인이 확인한 때). None 이면 창이 없다 — 앞이 아니다.

    Returns:
        앞이면 True(그 창에서 빠진다).
    """
    return window is not None and ts < window.replace(microsecond=0)
