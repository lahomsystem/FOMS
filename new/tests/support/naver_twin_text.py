"""네이버 견줌 틀(``naver_twin``)이 쓰는 글 적기. 값을 종류와 차례가 드러나는 글로 바꾼다."""

from __future__ import annotations

import dataclasses
import datetime as dt
import re
from collections.abc import Iterator, Mapping
from types import FunctionType
from typing import Any

import sqlalchemy as sa
import time_machine
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session, scoped_session


class Writer:
    """값을 견줄 수 있는 글로 적는다. 종류와 차례가 드러나고, 돌 때마다 달라지는 것은 지운다.

    DB 가 스스로 찍은 시각(``CURRENT_TIMESTAMP``)은 멈출 수 없어 ``<DB 시각>`` 으로 적는다.
    """

    _STAMP = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?")

    def __init__(self, started: dt.datetime) -> None:
        self._started = started
        self._inside: list[int] = []

    def write(self, value: Any) -> str:
        if isinstance(value, str):
            return self._plain(value, "\n".join(map(repr, self._hide(value).split("\n"))))
        if isinstance(value, dt.datetime):
            return "<DB 시각>" if self._by_db(value, exact=True) else repr(value)
        if value is None or isinstance(value, (bool, int, float, bytes, type, FunctionType)):
            return self._plain(value, getattr(value, "__qualname__", None) or repr(value))
        if isinstance(value, (Session, scoped_session)):
            return "<DB 세션>"
        if id(value) in self._inside:
            return "<바깥에 이미 적은 것>"
        self._inside.append(id(value))
        try:
            return self._compound(value)
        finally:
            self._inside.pop()

    def _compound(self, value: Any) -> str:
        name = type(value).__name__
        mapper = sa.inspect(value, raiseerr=False)
        if hasattr(mapper, "mapper") and not isinstance(value, type):
            return self._block(name, [(key, self._column(value, key)) for key in mapper.mapper.column_attrs.keys()])
        if isinstance(value, BaseException):
            parts = [("글", str(value)), *vars(value).items()]
            return self._block(name, parts + ([("까닭", value.__cause__)] if value.__cause__ else []))
        if hasattr(value, "get_data") and hasattr(value, "status_code"):
            return self._block(name, [("상태", value.status_code), ("머리글", list(value.headers)),
                                      ("몸", value.get_data(as_text=True))])
        if isinstance(value, Mapping):
            return self._block(name, [(self.write(key), item) for key, item in value.items()])
        if isinstance(value, (set, frozenset)):
            return self._block(name, [("", item) for item in sorted(value, key=repr)])
        if isinstance(value, (list, tuple, Row)):
            return self._block(name, [("", item) for item in value])
        if isinstance(value, Iterator):
            return self._block("차례로 내는 것", [("", item) for item in value])
        if type(value).__repr__ is object.__repr__ or dataclasses.is_dataclass(value):
            return self._block(name, list(getattr(value, "__dict__", {}).items()) or [
                (slot, getattr(value, slot, None)) for slot in getattr(type(value), "__slots__", ())])
        return self._hide(re.sub(r"0x[0-9a-fA-F]+", "0x", repr(value)))

    @staticmethod
    def _column(row: Any, key: str) -> Any:
        try:
            return getattr(row, key)
        except sa.exc.SQLAlchemyError as error:
            return type(error)

    def _block(self, name: str, items: list[tuple[str, Any]]) -> str:
        lines = [f"{name}("]
        for key, item in items:
            text = self.write(item).replace("\n", "\n    ")
            lines.append(f"    {key} = {text}" if key else f"    {text}")
        return "\n".join([*lines, ")"])

    @staticmethod
    def _plain(value: Any, text: str) -> str:
        known = (str, int, float, bytes, bool, type(None), FunctionType)
        return text if type(value) in known else f"{type(value).__name__}:{text}"

    def _hide(self, text: str) -> str:
        def swap(found: re.Match[str]) -> str:
            try:
                stamp = dt.datetime.fromisoformat(found[0])
            except ValueError:
                return found[0]
            return "<DB 시각>" if self._by_db(stamp, exact=bool(found[1])) else found[0]

        return self._STAMP.sub(swap, text)

    def _by_db(self, stamp: dt.datetime, *, exact: bool) -> bool:
        """견주는 동안의 진짜 시각인가. 다른 시각은 모두 멈춰 있으니 진짜 시각은 DB 만 찍을 수 있다."""
        if stamp.tzinfo:
            stamp = stamp.astimezone(dt.timezone.utc).replace(tzinfo=None)
        slack = dt.timedelta(seconds=1 if exact else 60)
        return any(self._started - slack <= stamp - dt.timedelta(hours=hours) <= real_now() + slack
                   for hours in (0, 9))


def real_now() -> dt.datetime:
    """멈춰 두지 않은 진짜 시각(UTC)."""
    hatch = time_machine.escape_hatch
    clock = hatch.datetime.datetime if hatch.is_travelling() else dt.datetime
    return clock.now(dt.timezone.utc).replace(tzinfo=None)
