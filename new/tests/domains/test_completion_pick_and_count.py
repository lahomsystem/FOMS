"""완료 화면에서 관리자가 고르는 것과 '이번 주' 집계, 보는 사람에 따른 화면 갈래."""
from __future__ import annotations

from typing import Any

import pytest

from foms.persistence.main.models import PartnerOrg
from tests.support.completion_answer_seed import (
    add, add_house, add_order, add_user, ask, fix_today, login,
)

_LABEL = "12월 14일(월) ~ 20일(일)"


@pytest.fixture
def boss(app, client, monkeypatch) -> Any:
    fix_today(monkeypatch)
    monkeypatch.delenv("FOMS_REMAKE_ENABLED", raising=False)
    login(client, add_user("boss_one", "시험관리자", "CS", role="ADMIN"))


def _week_orders() -> None:
    """이번 주 다섯 집(끝남 셋 · AS 하나 · 남음 하나)과 지난 주 · 다음 주 한 집씩."""
    for day, status, manager in (
        ("2026-12-13", "CS", "시험영업가"),
        ("2026-12-14", "CS", "시험영업가"),
        ("2026-12-16", "COMPLETED", "시험영업가"),
        ("2026-12-17", "AS_COMPLETED", "시험영업나"),
        ("2026-12-18", "AS_RECEIVED", "시험영업나"),
        ("2026-12-20", "CONSTRUCTION", "시험영업나"),
        ("2026-12-21", "CS", "시험영업나"),
    ):
        add_order(erp_construction_date=day, status=status, manager_name=manager)


def _count(total: int, done: int, as_open: int, left: int) -> dict:
    return {"total": total, "done": done, "as": as_open, "left": left, "label": _LABEL}


def test_week_counts_monday_to_sunday_by_status(client, boss) -> None:
    _week_orders()
    assert ask(client)["data"]["week"] == _count(5, 3, 1, 1)


def test_week_follows_the_picked_manager(client, boss) -> None:
    _week_orders()
    assert ask(client, manager=" 시험영업가 ")["data"]["week"] == _count(2, 2, 0, 0)
    assert ask(client, manager="시험영업나")["data"]["week"] == _count(3, 1, 1, 1)


def test_week_follows_the_picked_worker(client, boss) -> None:
    add_house("시험영업가", ["시험기사가"])
    add_house("시험영업나", ["시험기사나", "시험기사다"])
    add_house("시험영업나", ["시험기사나"], day="2026-12-15", status="AS_RECEIVED")
    assert ask(client, worker=" 시험기사나 ")["data"]["week"] == _count(2, 1, 1, 0)
    assert ask(client, worker="시험기사다")["data"]["week"] == _count(1, 1, 0, 0)


def test_week_counts_only_the_picked_partner(client, boss) -> None:
    org = add(PartnerOrg(name="시험협력사가"))
    add_order(erp_construction_date="2026-12-14", partner_org_id=org.id)
    add_order(erp_construction_date="2026-12-15")
    assert ask(client, partner_org=str(org.id))["data"]["week"] == _count(1, 1, 0, 0)
    assert ask(client)["data"]["week"] == _count(2, 2, 0, 0)


@pytest.mark.parametrize("pick", [{"worker": " 시험기사나 "}, {"manager": " 시험영업나 "}])
def test_picking_a_person_narrows_every_list(client, boss, pick) -> None:
    add_house("시험영업가", ["시험기사가"])
    wanted = add_house("시험영업나", ["시험기사나"]).id
    body = ask(client, **pick)
    assert [row["id"] for row in body["orders"]] == [wanted]
    assert [row["order_id"] for row in body["as_visits"]] == [wanted]
    assert [row["order_id"] for row in body["work_days"]] == [wanted]
    assert body["data"]["options"] == {
        "workers": ["시험기사가", "시험기사나"], "managers": ["시험영업가", "시험영업나"],
    }


def test_options_are_sorted_once_and_skip_orders_without_a_manager(client, boss) -> None:
    names = ["하", "바", "다", "가", "마", "라"]  # 여섯이면 차례를 안 맞춘 답이 우연히 맞기 어렵다
    add_house("시험영업하", [f"시험기사{n}" for n in names])
    for name in names:
        add_house(f"시험영업{name}", ["시험기사가"])
    add_order()
    add_order(manager_name="-")
    assert ask(client)["data"]["options"] == {
        "workers": [f"시험기사{n}" for n in sorted(names)], "managers": [f"시험영업{n}" for n in sorted(names)],
    }


@pytest.mark.parametrize(("role", "team", "view"), [
    ("ADMIN", "CONSTRUCTION", "boss"),
    (" admin ", "SALES", "boss"),
    ("STAFF", None, "boss"),
    ("STAFF", "CS", "boss"),
    ("STAFF", "SALES", "sales"),
    ("STAFF", "MEASURE", "sales"),
    ("STAFF", " sales ", "sales"),
    ("STAFF", " construction ", "field"),
])
def test_view_follows_role_and_team(client, app, monkeypatch, role, team, view) -> None:
    fix_today(monkeypatch)
    login(client, add_user("who_one", "시험사람", team, role=role))
    assert ask(client)["data"]["view"] == view
