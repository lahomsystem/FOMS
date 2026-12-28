"""휴지통 화면과 휴대폰 삭제 창의 템플릿이 옛것과 같은 화면을 그리는지 본다."""

from __future__ import annotations

from html.parser import HTMLParser
from types import SimpleNamespace
from typing import Any

import pytest
from flask import render_template

from app import app

Event = tuple[str, str, tuple[tuple[str, str], ...]]


class _Page(HTMLParser):
    """태그 · 속성 · 글을 차례대로 적는다. 빈칸만 있는 글은 뺀다."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[Event] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.events.append(("열기", tag, tuple((name, value or "") for name, value in attrs)))

    def handle_endtag(self, tag: str) -> None:
        self.events.append(("닫기", tag, ()))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.events.append(("글", text, ()))


def _events(html: str) -> list[Event]:
    page = _Page()
    page.feed(html)
    return page.events


def _drop_block(events: list[Event], starts: Any) -> list[Event]:
    """`starts` 가 고른 여는 태그부터 그 닫는 태그까지 뺀다."""
    out: list[Event] = []
    skipping = ""
    for index, event in enumerate(events):
        if skipping:
            skipping = "" if event[:2] == ("닫기", skipping) else skipping
        elif event[0] == "열기" and starts(events, index):
            skipping = event[1]
        else:
            out.append(event)
    return out


def _attr(event: Event, name: str) -> str | None:
    return dict(event[2]).get(name)


def _old_only(events: list[Event], index: int) -> bool:
    tag = events[index][1]
    body = events[index + 1][1] if index + 1 < len(events) else ""
    return (tag == "style" and ".options-summary" in body) or (tag == "script" and "select-all-trash" in body)


def _new_only(events: list[Event], index: int) -> bool:
    event = events[index]
    asset = (_attr(event, "src") or _attr(event, "href") or "")
    if event[1] == "link":
        return False
    return "order-trash" in asset or (event[1] == "template" and _attr(event, "data-otrash-full-load") is not None)


def _plain(event: Event) -> Event:
    """모양과 동작을 옮기며 바뀐 속성만 지운다."""
    kind, tag, attrs = event
    kept = []
    for name, value in attrs:
        if name in ("style", "onclick", "data-ask-first"):
            continue
        if name == "class":
            value = " ".join(word for word in value.split() if not word.startswith("otrash-"))
            if not value:
                continue
        kept.append((name, value))
    return kind, tag, tuple(kept)


def _sends(event: Event) -> Event:
    """새 화면의 복원 단추는 스크립트가 실려 물을 준비가 된 뒤에 보내는 단추로 바뀐다. 그 뒤의 모습으로 본다."""
    kind, tag, attrs = event
    if _attr(event, "data-ask-first") is None:
        return event
    assert ("type", "button") in attrs, "스크립트가 오기 전에는 보내지 않는 단추여야 한다"
    return kind, tag, tuple(("type", "submit") if pair == ("type", "button") else pair for pair in attrs)


def _order(number: int, **values: Any) -> SimpleNamespace:
    base = dict(id=number, received_date="2026-01-02", customer_name="홍길동", phone="010-0000-0000",
                address="서울시 어딘가", product="붙박이장", options="", notes="", original_status="RECEIVED",
                deleted_at=None, is_unrestorable_draft=False)
    return SimpleNamespace(**{**base, **values})


ORDERS = [
    _order(1, options='{"product_name": "옷장", "color": "흰색", "extra_key": "값", "misc": ""}'),
    _order(2, options='{"색상": "흰색", "규격": "1200"}', customer_name="김철수", notes="비고"),
    _order(3, options="아주 긴 옵션 " * 6),
    _order(4, options="짧은 옵션", original_status="없는 상태"),
    _order(5, is_unrestorable_draft=True, original_status=None),
]


def _both(old: str, new: str, **context: Any) -> tuple[str, str]:
    with app.test_request_context("/trash"):
        return render_template(old, **context), render_template(new, **context)


@pytest.mark.parametrize("parent", ["orders/layout.html", "orders/gnav_swap_shell.html"])
@pytest.mark.parametrize("orders", [ORDERS, []], ids=["주문 있음", "비었음"])
def test_trash_page_draws_the_same(parent: str, orders: list[SimpleNamespace]) -> None:
    old, new = _both("orders/trash.html", "order_trash/trash.html",
                     orders=orders, search_term="홍", parent_template=parent)
    before = [_plain(event) for event in _drop_block(_events(old), _old_only)]
    after = [_plain(_sends(event)) for event in _drop_block(_events(new), _new_only)
             if not (event[1] == "link" and "order-trash" in (_attr(event, "href") or ""))]
    assert after == before

    assert "onclick" not in new.split('id="trash-action-form"')[-1].split("</form>")[0]
    assert new.count('data-ask-first="선택한 주문을 복원하시겠습니까?"') == (1 if orders else 0)
    assert new.count("otrash-col-check") == (1 if orders else 0)
    assert new.count("otrash-toggle") == old.count("toggle-options\" style")
    assert ("data-otrash-full-load" in new) == (parent == "orders/layout.html")


@pytest.mark.parametrize("delete", [
    {"can": True, "version": 3, "guard": {"level": "warn", "label": "도면이 나갔어요"}},
    {"can": True, "version": 1},
    {"can": False},
])
def test_mobile_delete_sheet_draws_the_same(delete: dict[str, Any]) -> None:
    old, new = _both("orders/partials/order_delete_mobile_sheet.html", "order_trash/order_delete_mobile_sheet.html",
                     mobile_delete=delete, order=_order(7), return_to="/")
    assert new.split() == old.split()
