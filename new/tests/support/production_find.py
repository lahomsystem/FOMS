"""그려진 생산 화면에서 주문 줄 · 도면 카드 · 날짜 장 · 날짜 단추 · 단추를 찾는다 — 화면 모양을 아는 곳은 여기 하나다.

시험은 "이 주문의 줄", "이 도면의 카드"라고만 말한다. 줄 모양이 바뀌면 이 파일만 고친다. 자를 때는 꼬리표의 짝을 세어
그 줄이 끝나는 자리까지 정확히 자르므로, 옆 줄의 글이 섞여 들어오지 않는다.

    html = open_home(client, who, tab="parts")
    assert buttons(card_of(html, order)) == [...]
    assert not has_row(html, other)
    assert has_row(pane_of(html, "none"), order)    # '시공일 없음' 장 안의 줄

찾는 것이 없으면 화면에 무엇이 있었는지 알려 주며 실패한다. 없다는 것을 확인할 때는 ``has_row`` · ``has_card`` · ``has_pane`` 을 쓴다.
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass
from functools import lru_cache
from html.parser import HTMLParser
from typing import Any

#: 첫 화면에서 주문 한 줄을 뜻하는 표지 — 날짜 탭의 줄 · 공정 탭의 줄.
ROW_MARKS = ("data-foms-home-dayrow", "data-foms-home-qrow")
#: 날짜 장 하나를 뜻하는 표지.
PANE_MARK = "data-foms-home-daypane"
#: 날짜 단추(왼쪽 · 위쪽 날짜 띠) 하나를 뜻하는 표지.
DAY_BUTTON_MARK = "data-foms-home-daybtn"
#: 닫는 꼬리표가 없는 것들.
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())


@dataclass
class _Element:
    """화면에 있는 꼬리표 하나와, 그것이 시작하고 끝나는 자리."""

    tag: str
    attrs: dict[str, str | None]
    start: int
    end: int


class _Elements(HTMLParser):
    """화면 글 전체를 한 번 읽어 꼬리표마다 시작과 끝 자리를 적어 둔다."""

    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self._line_starts = [0]
        for line in html.split("\n"):
            self._line_starts.append(self._line_starts[-1] + len(line) + 1)
        self._html = html
        self._open: list[_Element] = []
        self.found: list[_Element] = []
        self.feed(html)
        self.close()

    def _here(self) -> int:
        line, column = self.getpos()
        return self._line_starts[line - 1] + column

    def _add(self, tag: str, attrs: list[tuple[str, str | None]]) -> _Element:
        start = self._here()
        element = _Element(tag, dict(attrs), start, start + len(self.get_starttag_text() or ""))
        self.found.append(element)
        return element

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = self._add(tag, attrs)
        if tag not in VOID:
            element.end = len(self._html)  # 끝내 닫히지 않으면 화면 끝까지로 본다
            self._open.append(element)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._add(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self._open) - 1, -1, -1):
            if self._open[i].tag == tag:
                here = self._here()
                for left_open in self._open[i + 1:]:  # 닫는 것을 빠뜨린 안쪽 꼬리표는 여기서 함께 끝난다
                    left_open.end = here
                self._open[i].end = self._html.index(">", here) + 1
                del self._open[i:]
                return


@lru_cache(maxsize=8)
def _elements(html: str) -> tuple[_Element, ...]:
    """화면에 있는 꼬리표를 나온 차례대로. 같은 화면에서 여러 번 찾아도 한 번만 읽는다."""
    return tuple(_Elements(html).found)


def _order_id(order: Any) -> str:
    """주문 값이나 주문 번호를 화면에 적히는 번호 글자로 바꾼다."""
    return str(getattr(order, "id", order))


def _rows(html: str) -> list[tuple[str, _Element]]:
    """화면에 있는 줄 — (주문 번호, 자리)."""
    return [(e.attrs[mark] or "", e) for e in _elements(html) for mark in ROW_MARKS if mark in e.attrs]


def has_row(html: str, order: Any) -> bool:
    """이 주문의 줄이 화면에 있는가."""
    return any(number == _order_id(order) for number, _ in _rows(html))


def row_of(html: str, order: Any) -> str:
    """첫 화면에서 이 주문의 줄 하나를 잘라 준다. 줄이 여럿이면(공정 탭의 여러 공정) 맨 먼저 나오는 줄이다."""
    rows = _rows(html)
    for number, element in rows:
        if number == _order_id(order):
            return html[element.start:element.end]
    shown = ", ".join(dict.fromkeys(f"{number}번" for number, _ in rows)) or "없음"
    raise AssertionError(f"주문 {_order_id(order)}번 줄이 화면에 없습니다. 화면에 있는 주문: {shown}")


def _day_key(day: str | datetime.date) -> str:
    """날짜 값이나 날 열쇠 글자(``"2026-01-02"`` · ``"none"`` · ``"recent"`` 따위)를 화면에 적히는 열쇠로 바꾼다."""
    return day.isoformat() if isinstance(day, datetime.date) else day


def _day_element(html: str, mark: str, day: str | datetime.date) -> _Element | None:
    """이 표지에 이 날 열쇠가 적힌 첫 꼬리표."""
    key = _day_key(day)
    return next((e for e in _elements(html) if e.attrs.get(mark) == key), None)


def _cut_day(html: str, mark: str, day: str | datetime.date, what: str) -> str:
    """이 날의 꼬리표를 잘라 준다. 없으면 화면에 있는 날들을 알려 주며 실패한다(``what`` = 안내 글에 쓸 이름)."""
    element = _day_element(html, mark, day)
    if element is not None:
        return html[element.start:element.end]
    shown = ", ".join(dict.fromkeys(e.attrs[mark] or "" for e in _elements(html) if mark in e.attrs)) or "없음"
    raise AssertionError(f"{_day_key(day)} {what} 화면에 없습니다. 화면에 있는 날: {shown}")


def has_pane(html: str, day: str | datetime.date) -> bool:
    """이 날의 날짜 장이 화면에 있는가."""
    return _day_element(html, PANE_MARK, day) is not None


def pane_of(html: str, day: str | datetime.date) -> str:
    """날짜 탭에서 이 날의 장 하나를 잘라 준다. ``day`` 는 날짜 값이나 날 열쇠(시공일 없는 장은 ``"none"``)다."""
    return _cut_day(html, PANE_MARK, day, "날짜 장이")


def day_button(html: str, day: str | datetime.date) -> str:
    """날짜 띠에서 이 날의 단추 하나를 잘라 준다. ``day`` 는 :func:`pane_of` 와 같다."""
    return _cut_day(html, DAY_BUTTON_MARK, day, "날짜 단추가")


def _card_key(order: Any, sheet: int) -> str:
    """이 주문의 몇째 도면인지로 도면 열쇠를 찾는다(첫 도면이 0)."""
    keys = order.keys
    if not 0 <= sheet < len(keys):
        raise AssertionError(f"주문 {_order_id(order)}번은 도면이 {len(keys)}장이라 sheet={sheet} 도면이 없습니다. 첫 도면이 0입니다.")
    return keys[sheet]


def _find_card(html: str, order: Any, sheet: int) -> _Element | None:
    """이 도면의 카드 자리. 열쇠가 같아도 다른 주문의 카드면 고르지 않는다."""
    key, number = _card_key(order, sheet), _order_id(order)
    for element in _elements(html):
        if element.attrs.get("data-key") == key and element.attrs.get("data-order-id", number) == number:
            return element
    return None


def has_card(html: str, order: Any, sheet: int = 0) -> bool:
    """이 도면의 카드가 화면에 있는가."""
    return _find_card(html, order, sheet) is not None


def card_of(html: str, order: Any, sheet: int = 0) -> str:
    """이 도면의 카드 하나를 잘라 준다. 같은 도면이 두 번 나오면 맨 먼저 나오는 카드다."""
    card = _find_card(html, order, sheet)
    if card is not None:
        return html[card.start:card.end]
    shown = ", ".join(f"주문 {e.attrs.get('data-order-id')}번 {e.attrs.get('data-no')}/{e.attrs.get('data-of')}"
                      for e in _elements(html) if "data-key" in e.attrs) or "없음"
    raise AssertionError(f"주문 {_order_id(order)}번의 {sheet + 1}번째 도면 카드가 화면에 없습니다. 화면에 있는 카드: {shown}")


def pieces(fragment: str) -> list[list[str]]:
    """이 조각 바로 아래에 있는 것들을 나온 차례대로 — 저마다 클래스 이름 목록으로 준다. 그 안쪽의 것은 넣지 않는다."""
    found, end = [], 0
    for element in _elements(fragment)[1:]:
        if element.start >= end:
            found.append((element.attrs.get("class") or "").split())
            end = element.end
    return found


class _Buttons(HTMLParser):
    """단추마다 눈에 보이는 글을 모은다. 숨긴 것과 아이콘(화면 읽기에서 뺀 것 · 그림)은 읽지 않는다."""

    def __init__(self, fragment: str) -> None:
        super().__init__(convert_charrefs=True)
        self._open: list[tuple[str, bool, bool]] = []  # (꼬리표, 읽지 않는 칸인가, 단추인가)
        self._just_closed = False
        self.texts: list[str] = []
        self.feed(fragment)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in VOID:
            return
        values = dict(attrs)
        unseen = "hidden" in values or values.get("aria-hidden") == "true"
        skip = unseen or tag in ("svg", "script", "style", "template")
        button = tag == "button" or values.get("role") == "button"
        if button and not skip and not any(s for _, s, _ in self._open):
            self.texts.append("")
        elif self._just_closed:
            self._read(" ")  # 나란히 선 두 칸의 글이 한 낱말로 붙지 않게 띄운다
        self._just_closed = False
        self._open.append((tag, skip, button))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """스스로 닫는 꼬리표(그림 조각)에는 읽을 글이 없다."""

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self._open) - 1, -1, -1):
            if self._open[i][0] == tag:
                del self._open[i:]
                self._just_closed = True
                return

    def handle_data(self, data: str) -> None:
        self._just_closed = False
        self._read(data)

    def _read(self, text: str) -> None:
        if any(button for _, _, button in self._open) and not any(skip for _, skip, _ in self._open):
            self.texts[-1] += text


def buttons(fragment: str) -> list[str]:
    """이 조각에서 눈에 보이는 단추 글을 나온 차례대로 준다.

    빈칸은 하나로 줄이고 앞뒤를 다듬는다. 숨긴 단추와, 도면 그림처럼 글이 없는 단추는 넣지 않는다. 눌리지 않게 막아 둔
    단추는 글이 보이므로 넣는다. 단추처럼 꾸민 링크는 단추가 아니라서 넣지 않는다.
    """
    return [text for text in (" ".join(t.split()) for t in _Buttons(fragment).texts) if text]
