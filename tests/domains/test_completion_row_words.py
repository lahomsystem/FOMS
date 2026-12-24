"""완료 목록 한 줄에 적는 말 — 날짜 · 이번 주 · 시공 기사 · 주소 · 재시공."""
from __future__ import annotations

from typing import Any

import pytest

from tests.support.completion_answer_seed import add_order, add_user, ask, fix_today, login


@pytest.fixture
def boss(app, client, monkeypatch) -> Any:
    fix_today(monkeypatch)
    monkeypatch.delenv("FOMS_REMAKE_ENABLED", raising=False)
    login(client, add_user("boss_one", "시험관리자", "CS", role="ADMIN"))


def _row(client: Any, order_id: int) -> dict:
    return next(row for row in ask(client)["orders"] if row["id"] == order_id)


@pytest.mark.parametrize(("day", "label", "this_week"), [
    ("2026-12-13", "12-13(일)", False),
    ("2026-12-14", "12-14(월)", True),
    ("2026-12-15", "12-15(화)", True),
    ("2026-12-16", "오늘", True),
    ("2026-12-17", "12-17(목)", True),
    ("2026-12-18", "12-18(금)", True),
    ("2026-12-19 10:00", "12-19(토)", True),
    ("2026-12-20", "12-20(일)", True),
    ("2026-12-21", "12-21(월)", False),
    ("2026-12-23", "12-23(수)", False),
    (None, "", False),
])
def test_construction_day_label_and_this_week(client, boss, day, label, this_week) -> None:
    order = add_order(erp_construction_date=day)
    row = _row(client, order.id)
    assert (row["construction_iso"], row["construction_label"], row["this_week"]) == (day or "", label, this_week)


def test_unreadable_construction_day_has_no_label(client, boss) -> None:
    order = add_order(erp_construction_date="미정")
    assert _row(client, order.id)["construction_label"] == ""


@pytest.mark.parametrize(("written", "names"), [
    ("시험기사가, 시험기사나\n시험기사가,,", ["시험기사가", "시험기사나"]),
    ([{"name": " 시험기사다 "}, {"text": "시험기사라"}, {"value": "시험기사마"}, {}, "", "시험기사다"],
     ["시험기사다", "시험기사라", "시험기사마"]),
    (None, []),
    ([], []),
])
def test_worker_names_come_from_text_or_list(client, boss, written, names) -> None:
    order = add_order({"shipment": {"construction_workers": written}})
    row = _row(client, order.id)
    assert (row["workers"], row["worker_count"]) == (names, len(names))


@pytest.mark.parametrize(("site", "column", "shown"), [
    ({"address_full": " 서울 어딘가 2 ", "address": "서울 어딘가 3"}, "서울 어딘가 4", "서울 어딘가 2"),
    ({"address": "서울 어딘가 3"}, "서울 어딘가 4", "서울 어딘가 3"),
    ({}, " 서울 어딘가 4 ", "서울 어딘가 4"),
    ({}, "", ""),
])
def test_address_prefers_the_full_site_address(client, boss, site, column, shown) -> None:
    order = add_order({"site": site}, address=column)
    assert _row(client, order.id)["address"] == shown


@pytest.mark.parametrize(("status", "word"), [
    ("RECEIVED", "접수"),
    ("DRAWING_FIX", "도면 고치는 중"),
    ("TO_FACTORY", "제작 대기"),
    ("MAKING", "제작 중"),
    ("MADE", "제작 완료"),
])
def test_remake_status_word(client, boss, monkeypatch, status, word) -> None:
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    cycle = {
        "cycle_id": "r1", "no": 1, "status": status, "visit": {"date": "", "time": ""},
        "items": [{"name": "시험 문짝"}, {"name": "시험 선반"}], "note": "", "photo_ids": [],
    }
    order = add_order({"remake": {"current_cycle_id": "r1", "cycles": [cycle]}}, remake_status=status)
    assert _row(client, order.id)["remake"] == {
        "status": status, "label": word, "items_text": "시험 문짝 · 시험 선반", "visit_date": "", "visit_label": "",
    }
