"""펜 기록을 한 계정이 너무 자주 보내지 못하게 센다."""

from __future__ import annotations

import time

from foms.core.memo import TimedMemo

_WINDOW_SECONDS = 60.0
_MAX_TRACKED_USERS = 1000


class PenRate:
    """계정마다 최근 1분에 받은 횟수를 센다. 서버 프로세스마다 따로 센다."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._recent: TimedMemo[list[float]] = TimedMemo(_WINDOW_SECONDS, _MAX_TRACKED_USERS)
        self._known: set[int] = set()

    def too_many(self, user_id: int) -> bool:
        """이번 요청까지 세어 한도를 넘었으면 True.

        센 계정이 너무 많아지면 표를 통째로 비우고 다시 센다.
        """
        if user_id not in self._known and len(self._known) >= _MAX_TRACKED_USERS:
            self.forget_all()
        self._known.add(user_id)
        now = time.monotonic()
        hits = [at for at in self._recent.get(user_id, ()) if now - at < _WINDOW_SECONDS]
        hits.append(now)
        self._recent.put(user_id, hits)
        return len(hits) > self._limit

    def forget_all(self) -> None:
        self._known.clear()
        self._recent.forget_company()
