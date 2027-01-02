"""차수를 화면에 적을 글로 바꾼다. 배지 하나, 차수 줄, 도면 딱지에 쓰는 값이 전부다."""

from __future__ import annotations

import datetime
from typing import Any, NamedTuple, Optional

from foms.services.split_install.rounds import Product, Round, round_of, split_rounds
from foms.services.datetime_kst import get_today_kst

DONE_WORD = "시공 끝"
ASK_WORD = "완료 확인 전"


class Row(NamedTuple):
    """차수 줄 하나. ``tone`` 은 ``is-done`` · ``is-ask`` · ``is-now`` 이거나 비었다."""

    title: str
    names: str
    word: str
    tone: str


class Mark(NamedTuple):
    """도면 한 장에 붙이는 딱지."""

    no: int
    label: str
    is_done: bool
    is_now: bool


class Note(NamedTuple):
    """목록 칸에 적는 다른 차수 한 줄. 예: ``1차 12/28 시공 끝``"""

    text: str
    is_done: bool


class VisitDay(NamedTuple):
    """시공일 하나. ``is_done`` 은 그날 시공이 모두 끝났다는 뜻이다."""

    day: str
    is_done: bool


class SplitView(NamedTuple):
    """화면 하나에 적을 분할시공 정보."""

    now: Round
    rounds: tuple[Round, ...]
    rows: tuple[Row, ...]
    marks: dict[str, Mark]
    outside: frozenset[str]

    @property
    def badge(self) -> str:
        return f"분할 {self.now.no}차"

    @property
    def names(self) -> str:
        return _names(self.now.products, self.outside)

    @property
    def notes(self) -> tuple[Note, ...]:
        """이번 차수가 아닌 차수마다 한 줄. 일부만 끝난 차수는 남은 제품을 적는다."""
        today = get_today_kst().isoformat()
        return tuple(Note(_note_text(one, self.outside, today), one.is_over) for one in self.rounds if one.no != self.now.no)

    @property
    def days(self) -> tuple[VisitDay, ...]:
        """시공일 차례."""
        days = sorted({day for one in self.rounds for day in one.days})
        return tuple(VisitDay(day, all(one.is_over for one in self.rounds if day in one.days)) for day in days)

    @property
    def elsewhere(self) -> frozenset[str]:
        """이번 차수가 아닌 제품에만 이어진 도면."""
        return frozenset(key for key, mark in self.marks.items() if not mark.is_now)

    @property
    def elsewhere_title(self) -> str:
        """접어 둔 도면을 부르는 이름. 예: ``1차``"""
        numbers = {mark.no for mark in self.marks.values() if not mark.is_now}
        return f"{numbers.pop()}차" if len(numbers) == 1 else "다른 날"


def _title(one: Round) -> str:
    return f"{one.no}차 {one.label}"


def _note_text(one: Round, outside: frozenset[str], today: str) -> str:
    if one.is_over:
        return f"{_title(one)} {DONE_WORD}"
    left = tuple(product for product in one.products if not product.is_done)
    return f"{_title(one)} {_names(left, outside)} {ASK_WORD if one.day < today else '남음'}"


def _names(products: tuple[Product, ...], outside: frozenset[str]) -> str:
    return " · ".join(f"{one.name} (외주)" if one.ref in outside else one.name for one in products)


def _words(one: Round, now: Round, word: str, today: str) -> tuple[str, str]:
    """안 끝난 제품 줄에 적을 말과 색."""
    if one is now:
        return word, "is-now"
    return (ASK_WORD, "is-ask") if one.day < today else ("시공 전", "")


def _rows(rounds: tuple[Round, ...], now: Round, word: str, *, is_office: bool, outside: frozenset[str]) -> tuple[Row, ...]:
    today = get_today_kst().isoformat()
    rows = []
    for one in rounds:
        title = _title(one)
        done = tuple(product for product in one.products if product.is_done)
        left = tuple(product for product in one.products if not product.is_done)
        if done:
            rows.append(Row(title, _names(done, outside), DONE_WORD, "is-done"))
        text, tone = _words(one, now, word, today)
        if left and (is_office or tone != "is-ask"):
            rows.append(Row(title, _names(left, outside), text, tone))
    return tuple(rows)


def split_install(order: Any, day: Optional[str] = None, word: str = "이번 시공", *, is_office: bool = True,
                  by_first_day: bool = False) -> Optional[SplitView]:
    """분할시공 주문이면 화면에 적을 값, 아니면 ``None``.

    ``day`` 는 화면이 보고 있는 날이다. 그날 시공하는 제품이 없으면 ``None`` 이다. ``word`` 는 이번 차수 줄에 적는 말이다.
    ``is_office`` 가 거짓이면 현장 기사가 볼 화면이라 사무실이 확인할 줄을 뺀다.
    여러 날 시공하는 제품은 그날 차수에 함께 넣는다. ``by_first_day`` 면 시작하는 날로만 나눈다(첫날까지 만들어 두는 공장의 화면).
    """
    rounds = split_rounds(order, None if by_first_day else day)
    now = round_of(rounds, day)
    if now is None:
        return None
    outside = frozenset(product.ref for one in rounds for product in one.products if product.is_outside)
    marks = {key: Mark(one.no, one.label, key in one.done_keys, one is now) for one in rounds for key in one.keys}
    return SplitView(now, rounds, _rows(rounds, now, word, is_office=is_office, outside=outside), marks, outside)


def day_words(day: str) -> str:
    """화면 글에 쓰는 날짜. 달과 날을 우리말로 적는다."""
    date = datetime.date.fromisoformat(day)
    return f"{date.month}월 {date.day}일"
