"""목록 캐시 시험이 쓰는 가짜 Redis. 시킨 일을 차례대로 적고, 정한 명령에서 끊긴 척한다."""

from __future__ import annotations

import fnmatch
from typing import Any


class FakeRedis:
    def __init__(self, broken: tuple[str, ...] = ()) -> None:
        self.values: dict[str, str] = {}
        self.broken = broken
        self.asked: list[tuple[Any, ...]] = []

    def _note(self, *call: Any) -> None:
        self.asked.append(call)
        if call[0] in self.broken:
            raise ConnectionError(f"{call[0]} lost")

    def ping(self) -> bool:
        self._note("ping")
        return True

    def get(self, key: str) -> str | None:
        self._note("get", key)
        return self.values.get(key)

    def set(self, key: str, value: str, *, nx: bool, ex: int) -> bool | None:
        self._note("set", key, nx, ex)
        if key in self.values:
            return None
        self.values[key] = value
        return True

    def setex(self, key: str, seconds: int, value: str) -> bool:
        self._note("setex", key, seconds, value)
        self.values[key] = value
        return True

    def delete(self, *keys: str) -> int:
        self._note("delete", *keys)
        return sum(self.values.pop(key, None) is not None for key in keys)

    def unlink(self, *keys: str) -> int:
        self._note("unlink", *keys)
        return sum(self.values.pop(key, None) is not None for key in keys)

    def scan_iter(self, *, match: str, count: int):
        self._note("scan", match, count)
        yield from [key for key in self.values if fnmatch.fnmatchcase(key, match)]
