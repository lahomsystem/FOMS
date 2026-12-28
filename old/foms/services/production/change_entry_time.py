"""생산 '바뀐 것' — 도면 이력 줄의 시각을 읽고 창 시작과 견준다(초까지만 적힌 시각).

도면 이력(``drawing_transfer_history``)은 재전달 ``transferred_at`` · 수정 요청 ``at`` 을 ``'%Y-%m-%d %H:%M:%S'``(UTC naive, **초까지만**)로
적는다. '바뀐 것' 창 시작(생산에 들어온 때 · 본인이 [확인했어요]를 누른 때)은 이벤트 시각이라 백만분의 1초까지 있다. 그래서 도면 이력 줄은
창을 초까지 잘라 견주고 **같은 초는 '뒤'** 로 본다 — 같은 초 안의 앞뒤는 기록으로 가를 수 없어서, 바뀐 것을 놓치기보다 한 번 더 보이는
쪽으로 기울였다(사장님 답 198 ① "둘 다 고치기", 2026-12-02). 옛 판정은 잘린 시각(01:00:00)을 창(01:00:00.3)과 그대로 견줘, 생산에 들어온
그 초 안에 들어온 재전달 · 수정 요청을 '들어오기 전'으로 쳐서 '바뀐 것' · 날짜 줄 '바뀜' · 탭 숫자에서 뺐다.

읽는 곳은 :mod:`foms.services.production_change_alerts` 하나다(쿼리 0 — 이미 읽은 주문 JSON 과 창 값만 쓴다).
"""
from __future__ import annotations

import datetime
from typing import Any

__all__ = ["before_second", "parse_entry_time"]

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
