"""완료 목록의 작은 갈래를 옛 코드와 새 코드에 같은 값으로 물어 같은 답이 나오는지 본다."""

from __future__ import annotations

import logging
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.api.cs import dashboard as old_api
from foms.areas.completion.service import as_visits as new_visits
from foms.areas.completion.service import feed as new_feed
from foms.areas.completion.service import rows as new_rows
from foms.areas.completion.service import search as new_search
from foms.services.cs import completion_as_visits as old_visits
from foms.services.cs import completion_feed as old_feed
from foms.services.cs import completion_photo_groups as old_groups
from tests.support.completion_answer_seed import add_order, add_photo, add_user

HTML = [None, "", 0, "  ", "<p>다녀옴</p>", "<b>문 조정</b><br>끝", "  글만  ", 12]


@pytest.mark.parametrize("broken", [False, True])
@pytest.mark.parametrize("html", HTML, ids=repr)
def test_as_text_in_one_line(monkeypatch, caplog, html, broken):
    def boom(*_args: Any, **_kw: Any) -> str:
        raise ValueError("글을 못 바꿈")

    said = []
    for module in (old_visits, new_visits):
        if broken:
            monkeypatch.setattr(module, "as_content_html_to_text", boom)
        caplog.clear()
        with caplog.at_level(logging.DEBUG, logger=module.logger.name):
            answer = module._plain(html)
        records = [(r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records
                   if r.name == module.logger.name]
        said.append((answer, records))
    assert said[0] == said[1]


@pytest.mark.parametrize("ts", [None, "", "-", "None", "어제", "2026-12-15T02:00:00", "2026-12-15T23:30:00",
                                "2026-12-15", "2026-12-15T02:00:00+09:00", 0, 12], ids=repr)
def test_day_and_clock_of_a_record(ts):
    assert new_visits.kst_parts(ts) == old_visits.kst_parts(ts)


def _person(**given: Any) -> SimpleNamespace:
    values = {"role": "STAFF", "team": "", "id": 7, "username": "hong", "name": "홍길동"}
    values.update(given)
    return SimpleNamespace(**values)


PEOPLE = [None, _person(role=" admin "), _person(team="construction"), _person(team=" SALES "),
          _person(team="MEASURE"), _person(team="CS"), _person(team=None, role=None)]


@pytest.mark.parametrize("person", PEOPLE, ids=repr)
def test_view_chosen_for_a_person(app, person):
    with app.app_context():
        assert new_feed.completion_view_for(person) == old_feed.completion_view_for(person)


def _houses(ids: list[int]) -> tuple[list, dict]:
    two = {"shipment": {"construction_workers": ["홍길동", "김철수"]}}
    one = {"shipment": {"construction_workers": ["홍길동"]}}
    orders = [add_order(two), add_order(one), add_order(two)]
    seeds = [(orders[0], "a", "construction", ids[0]), (orders[0], "b", "construction", ids[1]),
             (orders[0], "c", "drawing", ids[2]), (orders[1], "d", "construction", ids[2]),
             (orders[2], "e", "construction", None), (orders[2], "f", "construction", 999999)]
    photos: dict[int, list] = {}
    for order, name, category, user_id in seeds:
        photos.setdefault(order.id, []).append(add_photo(order, name, category, user_id=user_id))
    return orders, photos


def test_people_who_uploaded_photos_of_a_shared_house(app):
    ids = [add_user("u_one", "홍길동", "CONSTRUCTION").id, add_user("u_two", "", "CS").id,
           add_user("u_three", "이영희", "CONSTRUCTION").id]
    orders, photos = _houses(ids)
    for part in (orders, orders[1:2], orders[2:], []):
        want = old_groups.load_uploaders(db_session, part, photos)
        assert new_rows._joint_uploaders(db_session, part, photos) == want
    assert len(old_groups.load_uploaders(db_session, orders, photos)) == 2


@pytest.mark.parametrize("words", ["#", "--", " , ", "010-0000-0000", "홍길동", "ㅎㄱㄷ", "홍", "없는 말"])
def test_search_with_words_that_leave_nothing_to_look_for(app, words):
    add_order(customer_name="홍길동")
    add_order(customer_name="이영희", phone="")
    want = old_api._load_completion_orders(db_session, search_q=words)
    got = new_search.load_completion_orders(db_session, search_q=words)
    assert [order.id for order in got] == [order.id for order in want]
