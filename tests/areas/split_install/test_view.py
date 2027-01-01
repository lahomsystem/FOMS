"""차수를 나누는 규칙과 화면에 적는 글.

음성 대조: 시공일이 하루인 주문, 지방 상차일 주문, 그날 시공이 없는 화면에는 아무것도 적지 않는다.
"""

from __future__ import annotations

import datetime

import pytest
from flask import render_template_string

import foms.services.split_install.rounds as rounds_module
import foms.services.split_install.view as view_module
from db import db_session
from foms.services.split_install.view import split_install
from tests.areas.split_install.scene import BAR, FIRST, FRIDGE, HANGER, POWDER, SECOND, drawing, order_of, split_order


@pytest.fixture(autouse=True)
def in_between(monkeypatch: pytest.MonkeyPatch) -> None:
    """1차와 2차 사이의 날."""
    monkeypatch.setattr(view_module, "get_today_kst", lambda: datetime.date(2026, 12, 30))


def _rows(oid: int, *args: object, **kwargs: object) -> list[tuple[str, str, str, str]]:
    seen = split_install(order_of(oid), *args, **kwargs)  # type: ignore[arg-type]
    return [] if seen is None else [tuple(row) for row in seen.rows]


def test_the_rows_say_what_is_over_and_what_is_next(client) -> None:
    oid = split_order(done=(BAR, POWDER), hanger=True)
    first = [("1차 12/28", "홈바장 · 파우더장", "시공 끝", "is-done"), ("1차 12/28", "시스템행거", "완료 확인 전", "is-ask")]
    second = ("2차 1/6", "냉장고장", "이번 출고", "is-now")
    assert _rows(oid, SECOND, "이번 출고") == [*first, second]
    assert _rows(oid, SECOND, "이번 출고", is_office=False) == [first[0], second]


def test_the_badge_follows_the_day_on_the_screen(client) -> None:
    order = order_of(split_order(done=(BAR, POWDER)))
    assert [split_install(order, day).badge for day in (FIRST, SECOND, None)] == ["분할 1차", "분할 2차", "분할 2차"]
    assert split_install(order, "2026-12-31") is None


def test_before_the_first_visit_the_later_items_wait(client) -> None:
    assert _rows(split_order(), FIRST) == [("1차 12/28", "홈바장 · 파우더장", "이번 시공", "is-now"), ("2차 1/6", "냉장고장", "시공 전", "")]


def test_only_drawings_of_other_items_are_set_aside(client) -> None:
    oid = split_order(done=(BAR, POWDER))
    seen = split_install(order_of(oid), SECOND)
    assert seen.elsewhere == {drawing(oid, 2), drawing(oid, 3)} and seen.elsewhere_title == "1차"
    mark = seen.marks[drawing(oid, 1)]
    assert (mark.label, mark.is_done, mark.is_now) == ("1/6", False, True)


def test_a_finished_item_marks_its_own_drawing_while_another_item_is_left(client) -> None:
    oid = split_order(done=(BAR,), hanger=True)
    marks = split_install(order_of(oid), SECOND).marks
    assert [marks[drawing(oid, n)].is_done for n in (1, 2, 3)] == [False, True, False]


def test_an_item_that_takes_two_days_is_part_of_the_second_day(client) -> None:
    order = order_of(split_order(days={BAR: f"{FIRST},{SECOND}", FRIDGE: SECOND, POWDER: FIRST}))
    seen = split_install(order, SECOND)
    assert [tuple(row)[:2] for row in seen.rows] == [("1차 12/28", "파우더장"), ("2차 1/6", "냉장고장 · 홈바장")]
    assert seen.elsewhere == {drawing(order.id, 3)}
    assert split_install(order, FIRST).names == "홈바장 · 파우더장"
    assert split_install(order, SECOND, by_first_day=True).names == "냉장고장"


def test_a_two_day_item_that_is_over_stays_in_the_first_round(client) -> None:
    order = order_of(split_order(days={BAR: f"{FIRST},{SECOND}", FRIDGE: SECOND}, done=(BAR, POWDER)))
    assert [row.names for row in split_install(order, SECOND).rows] == ["홈바장 · 파우더장", "냉장고장"]


def test_a_drawing_with_an_unknown_item_is_never_set_aside(client) -> None:
    seen = split_install(order_of(split_order(linked=False)), SECOND)
    assert (seen.elsewhere, seen.marks) == (frozenset(), {})


@pytest.mark.parametrize("days, regional", [({}, False), ({FRIDGE: SECOND}, True)])
def test_one_day_orders_and_loading_day_orders_stay_as_they_are(client, days, regional) -> None:
    order = order_of(split_order(days=days))
    order.is_regional = regional
    order.shipping_scheduled_date = "2026-12-27" if regional else None
    db_session.commit()
    assert split_install(order) is None


def test_a_finished_order_has_no_open_round(client) -> None:
    assert {row[3] for row in _rows(split_order("COMPLETED"))} == {"is-done"}


def test_the_pieces_are_drawn_once_for_every_screen(app, client) -> None:
    order = order_of(split_order(done=(BAR, POWDER)))
    page = ("{% from 'split_install/parts.html' import split_badge, split_rows, split_mark, split_more %}{% set s = split_install(order, day) %}"
            "{{ split_badge(s) }}{{ split_rows(s) }}{{ split_mark(s, one) }}{{ split_mark(s, two) }}{{ split_more(s, 'box', '도면', 2) }}")
    with app.test_request_context("/"):
        drawn, empty = (render_template_string(page, order=order, day=day, one=drawing(order.id, 1), two=drawing(order.id, 2))
                        for day in (SECOND, "2026-12-31"))
    assert '<span class="spl-b">분할 2차</span>' in drawn and '<span class="spl-t">1/6</span>' in drawn
    assert '<span class="spl-t is-done">시공 끝</span>' in drawn and ">1차 도면 2장 보기</button>" in drawn
    assert empty.strip() == ""


def test_an_outside_team_is_named(client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rounds_module, "outsource_of", lambda _order: frozenset({HANGER}))
    assert _rows(split_order(hanger=True), FIRST)[0][1] == "홈바장 · 파우더장 · 시스템행거 (외주)"
