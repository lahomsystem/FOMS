"""서버 메모리에 회사마다 따로 잠깐 기억해 두는 곳. 값은 사본 없이 그대로 주니, 고쳐 쓸 값이면 부르는 쪽에서 사본을 만든다."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable, Hashable
from typing import Any

from flask import has_request_context, request

from foms.core.company import company_id
from foms.core.threads import Lock

__all__ = ["TimedMemo", "once_per_request"]
_MISSING: Any = object()


class TimedMemo[Value]:
    """`seconds` 초 동안(math.inf 면 계속) 기억한다. `limit` 개를 넘으면 가장 오래 쓰지 않은 것부터 잊는다.

    시간이 지난 값은 `seconds` 마다 한 번, 다음 값을 넣을 때 함께 치운다. 열쇠가 계속 바뀌는 곳에서 쓸모없는 값이 쌓이지 않게 하려는 것이다.
    """

    def __init__(self, seconds: float, limit: int) -> None:
        self._seconds = seconds
        self._limit = limit
        self._lock = Lock()
        self._kept: OrderedDict[tuple[int, Hashable], tuple[float, Value]] = OrderedDict()
        self._times_forgotten = 0
        self._clean_after = 0.0

    def get(self, key: Hashable, default: Any = None) -> Any:
        full = (company_id.get(), key)
        with self._lock:
            since, value = self._kept.get(full, (0.0, _MISSING))
            if value is _MISSING or time.monotonic() - since >= self._seconds:
                return default
            self._kept.move_to_end(full)
            return value

    def put(self, key: Hashable, value: Value) -> None:
        self._keep(key, value, time.monotonic(), self._times_forgotten)

    def forget(self, key: Hashable) -> None:
        """이 프로세스에서만 잊는다(`forget_company` 도 같다).

        웹 서버는 프로세스가 둘이라, 다른 쪽은 시간이 다 될 때까지(math.inf 면 서버를 다시 켤 때까지) 옛 값을 준다.
        """
        with self._lock:
            self._times_forgotten += 1
            self._kept.pop((company_id.get(), key), None)

    def forget_company(self) -> None:
        with self._lock:
            self._times_forgotten += 1
            self._kept = OrderedDict(item for item in self._kept.items() if item[0][0] != company_id.get())

    def get_or_compute(self, key: Hashable, compute: Callable[[], Value], keep: Callable[[Value], object] | None = None) -> Value:
        """계산이 DB 를 기다리는 동안 다른 요청이 멈추지 않게 잠금 밖에서 계산한다. `keep` 이 거짓이라고 한 값은 기억하지 않는다."""
        found = self.get(key, _MISSING)
        if found is not _MISSING:
            return found
        started, times_forgotten = time.monotonic(), self._times_forgotten
        value = compute()
        if keep is None or keep(value):
            self._keep(key, value, started, times_forgotten)
        return value

    def _keep(self, key: Hashable, value: Value, since: float, times_forgotten: int) -> None:
        full = (company_id.get(), key)
        with self._lock:
            # 계산하는 사이 누가 잊으라고 했으면, 이 값은 바뀌기 전 자료로 계산한 것일 수 있다.
            if times_forgotten == self._times_forgotten:
                self._drop_expired()
                self._kept[full] = (since, value)
                self._kept.move_to_end(full)
                if len(self._kept) > self._limit:
                    self._kept.popitem(last=False)

    def _drop_expired(self) -> None:
        # 넣을 때마다 전부 훑으면 값이 많을수록 느려진다.
        now = time.monotonic()
        if now < self._clean_after:
            return
        self._clean_after = now + self._seconds
        for full in [full for full, (since, _) in self._kept.items() if now - since >= self._seconds]:
            del self._kept[full]


def once_per_request[Value](name: str, compute: Callable[[], Value]) -> Value:
    """요청 하나에서 한 번만 계산한다. 요청이 없는 긴 작업에서는 낡은 값이 남지 않게 매번 계산한다.

    모든 구역이 이름을 함께 쓰니 ``"구역.이름"`` 꼴로 적는다.
    """
    if not all(name.partition(".")):
        raise ValueError(f"이름은 '구역.이름' 꼴로 적는다: {name!r}")
    if not has_request_context():
        return compute()
    # g 는 바깥에 앱 문맥이 열려 있으면 다음 요청까지 이어지므로 요청마다 새로 생기는 environ 에 담는다.
    kept, full = request.environ.setdefault("foms.once_per_request", {}), (company_id.get(), name)
    if full not in kept:
        kept[full] = compute()
    return kept[full]
