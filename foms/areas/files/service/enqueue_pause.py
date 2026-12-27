"""일감을 맡기지 못했을 때 잠깐 다시 시도하지 않게 한다."""

from __future__ import annotations

import time

#: 맡기지 못한 뒤 이 서버가 다시 시도하지 않는 시간(초).
#: 목록 한 화면이 그림 수백 장을 부르므로, 막힌 대기열을 장마다 기다리지 않게 한다.
PAUSE_SECONDS = 60.0


class EnqueuePause:
    """다시 시도해도 되는 때를 기억한다."""

    def __init__(self) -> None:
        self.until = 0.0

    def is_on(self) -> bool:
        return time.monotonic() < self.until

    def start(self) -> None:
        self.until = time.monotonic() + PAUSE_SECONDS
