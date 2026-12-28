"""스레드와 잠금을 가져오는 문.

옛 코드를 글자 그대로 옮긴 구역이 쓴다. 새로 짜는 코드는 되도록 대기열(``foms.core.jobs``)에 맡긴다.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Event, Lock, RLock, Thread, local

__all__ = ["Event", "Lock", "RLock", "Thread", "ThreadPoolExecutor", "as_completed", "local"]
