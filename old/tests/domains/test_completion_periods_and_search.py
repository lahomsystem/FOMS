"""완료 목록의 기간(최근 30일 · 그 전)과 찾기."""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from tests.support.completion_answer_seed import add_order, add_user, ask, fix_today, login
from tests.support.completion_paths import _load_completion_orders


@pytest.fixture
def boss(app, client, monkeypatch) -> Any:
    fix_today(monkeypatch)
    monkeypatch.delenv("FOMS_REMAKE_ENABLED", raising=False)
    login(client, add_user("boss_one", "시험관리자", "CS", role="ADMIN"))


def _ids(body: dict) -> list[int]:
    return sorted(row["id"] for row in body["orders"])


@pytest.fixture
def dated(boss) -> dict:
    """오늘이 12월 16일일 때 최근 30일의 첫날은 11월 16일이다."""
    return {
        "first_day": add_order(erp_construction_date="2026-11-16").id,
        "day_before": add_order(erp_construction_date="2026-11-15").id,
        "undated": add_order().id,
        "old_as": add_order(erp_construction_date="2026-11-01", status="AS_RECEIVED").id,
    }


@pytest.mark.parametrize("period", ["recent", " RECENT "])
def test_recent_starts_thirty_days_ago_and_keeps_open_as(client, dated, period) -> None:
    assert _ids(ask(client, period=period)) == sorted([dated["first_day"], dated["old_as"]])


def test_older_keeps_undated_orders_and_leaves_open_as_out(client, dated) -> None:
    assert _ids(ask(client, period="older")) == sorted([dated["day_before"], dated["undated"]])


@pytest.mark.parametrize("params", [{}, {"period": "lately"}])
def test_without_a_known_period_every_order_shows_newest_number_first(client, dated, params) -> None:
    assert [row["id"] for row in ask(client, **params)["orders"]] == sorted(dated.values(), reverse=True)


@pytest.mark.parametrize("key", ["q", "search"])
def test_search_words_come_from_either_name_and_ignore_the_period(client, boss, key) -> None:
    wanted = add_order(customer_name="시험손님나", erp_construction_date="2026-01-05").id
    add_order()
    assert _ids(ask(client, period="recent", **{key: " 시험손님나 "})) == [wanted]


def test_focus_order_shows_that_order_alone(client, boss) -> None:
    wanted = add_order(erp_construction_date="2026-01-05").id
    add_order(customer_name="시험손님나")
    assert _ids(ask(client, focus_order=str(wanted), q="시험손님나", period="recent")) == [wanted]


@pytest.mark.parametrize(("words", "column", "value"), [
    ("ㄱㄴㄷ", "product", "가나다"),
    ("ㄹㅁㅂ", "address", "라마바 1"),
    ("ㅌㅍㅎ", "manager_name", "타파하"),
    ("ㄴㄷㄹ", "customer_name", "나다라"),
])
def test_initial_consonants_match_any_one_column(client, boss, words, column, value) -> None:
    wanted = add_order(**{column: value}).id
    add_order()
    assert _ids(ask(client, q=words)) == [wanted]


@pytest.mark.parametrize("words", ["   ", None])
def test_blank_search_words_read_the_list_as_usual(app, boss, words) -> None:
    orders = [add_order().id, add_order().id]
    found = _load_completion_orders(db_session, search_q=words)
    assert [order.id for order in found] == sorted(orders, reverse=True)


def _unfinished(day: str, **columns: Any) -> int:
    """그날 시공을 못 끝내고 돌아온 주문."""
    fail = {"id": "f1", "failed_at": f"{day}T01:00:00", "failed_by": "시험기사가", "reason": "site_issue",
            "detail": ""}
    return add_order({"construction_fail_history": [fail]}, erp_construction_date=day, **columns).id


def _work_day_ids(body: dict) -> list[int]:
    return sorted(row["order_id"] for row in body["work_days"])


@pytest.mark.parametrize(("period", "day"), [("recent", "2026-11-16"), ("older", "2026-11-15")])
def test_unfinished_days_follow_the_chosen_period(client, boss, period, day) -> None:
    made = {when: _unfinished(when) for when in ("2026-11-16", "2026-11-15")}
    assert _work_day_ids(ask(client, period=period)) == [made[day]]


@pytest.mark.parametrize("key", ["focus_order", "q"])
def test_unfinished_days_narrow_to_the_asked_order(client, boss, key) -> None:
    wanted = _unfinished("2026-12-10", customer_name="시험손님나")
    _unfinished("2026-12-10")
    value = {"focus_order": str(wanted), "q": "시험손님나"}[key]
    assert _work_day_ids(ask(client, **{key: value})) == [wanted]


def test_unfinished_days_use_the_same_mine_rule_as_the_other_lists(client, boss) -> None:
    """담당 칸 뒤에 빈칸이 붙은 주문은 '내 것' 목록에 나오지 않는다(옛 동작 그대로)."""
    login(client, add_user("sales_one", "시험영업가", "SALES"))
    wanted = _unfinished("2026-12-10", manager_name="시험영업가")
    _unfinished("2026-12-10", manager_name="시험영업가 ")
    assert _work_day_ids(ask(client)) == [wanted]
