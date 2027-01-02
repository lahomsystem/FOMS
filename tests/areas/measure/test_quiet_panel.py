"""실측 현황의 날짜 칸 · 날짜 요약 · 지역 묶음에서 드물게 지나는 갈래를 옛 코드와 견준다."""
from __future__ import annotations

import copy
from datetime import date

import pytest

from db import db_session
from foms.api.measurement import routes as old_api
from foms.areas.measure.schemas import region as new_region
from foms.areas.measure.service import main_rows as new_rows
from foms.areas.measure.service import panel as new_panel
from foms.services import measurement_read_model as old_model
from models import Order
from tests.domains.test_measure_same_as_old_rows import CHECKS, FIRST, _base, _same, _users
from tests.domains.test_measure_same_as_old_views import SUMMARY, _stopped_clock, ask  # noqa: F401
from tests.support.session_login import login_new_user

#: 달력에 없는 날. 날짜를 모을 때 걸러진다.
NO_SUCH_DAY = "2026-12-32"


def _order(name: str, day: str, **more) -> Order:
    sheet = {"schedule": {"measurement": {"date": day}}, "parties": {"customer": {"name": name}}}
    more.setdefault("structured_data", sheet if more.get("is_erp_order") else {})
    return Order(received_date="2026-12-01", customer_name=name, phone="010-0000-0000", address="서울 강남구 1",
                 product="붙박이장", status="RECEIVED", measurement_date=day, **more)


@pytest.fixture
def _odd_orders(app):  # noqa: ARG001
    """자가실측을 다 끝낸 것, 달력에 없는 날이 섞인 것, 평범한 것."""
    db_session.add(_order("홍길동", "2026-12-16", is_self_measurement=True, **dict.fromkeys(CHECKS, True)))
    db_session.add(_order("김철수", f"2026-12-16, {NO_SUCH_DAY}", is_erp_order=True))
    db_session.add(_order("이영희", "2026-12-17"))
    db_session.commit()


@pytest.mark.usefixtures("_odd_orders")
def test_date_cards_skip_finished_self_visits_and_unreadable_days(app):
    with app.test_request_context("/"):
        cases = [(user, mine) for user in _users() for mine in (True, False)]
        _compare_cards(cases)


def _compare_cards(cases):
    for user, mine in cases:
        result = _same(old_model.compute_measurement_panel_assembly, new_panel.compute_measurement_panel_assembly,
                       _base(), user, mine, "2026-12-16", FIRST, date(2027, 1, 5), FIRST.isoformat(), "2027-01-05")
        if not mine:
            assert sum(card["count"] for card in result["panel_summary_stat_cards"]) == 2


@pytest.mark.usefixtures("_odd_orders")
def test_summary_skips_finished_self_visits_and_unreadable_days(client, ask):  # noqa: F811
    login_new_user(client, "qa_admin", "ADMIN")
    (status, body, _headers), _given = ask(SUMMARY)
    assert status == 200
    names = [case["customer_name"] for day in body["panel_dates"] for case in day["cases"]]
    assert sorted(names) == ["김철수", "이영희"]


@pytest.mark.parametrize("day", ["", "2026-12-16", "추후통보"])
def test_window_without_any_choice_takes_every_dated_order(day):
    old, new = old_model._order_matches_measurement_window, new_rows._order_matches_measurement_window
    order = _order("홍길동", day)
    assert new(order) == old(order) == (day == "2026-12-16")


@pytest.mark.parametrize("address", ["경기", "서울", "세종", "경기 수원시", "어딘가", "", None])
def test_region_key_of_a_short_address(address):
    assert new_region.measurement_region_key(address) == old_api.measurement_region_key(address)


@pytest.mark.parametrize("addresses", [
    ["경기 가람군 1", "가람군 2"],
    ["경기 가람군 1", "강원 가람군 2", "가람군 3"],
    ["가람군 1", "가람군 2"],
])
def test_missing_province_is_borrowed_only_when_there_is_one(addresses):
    was = [{"address": address, "is_regional": False} for address in addresses]
    now = copy.deepcopy(was)
    old_api.annotate_measurement_case_groups(was)
    new_region.annotate_measurement_case_groups(now)
    assert now == was


@pytest.mark.usefixtures("_odd_orders")
def test_date_cards_skip_an_order_whose_sheet_moved_out_of_the_window(app):
    sheet = {"schedule": {"measurement": {"date": "2026-11-02"}}, "parties": {"customer": {"name": "홍길동"}}}
    db_session.add(_order("홍길동", "2026-12-18", is_erp_order=True, structured_data=sheet))
    db_session.commit()
    with app.test_request_context("/"):
        _compare_cards([(user, False) for user in _users()])
