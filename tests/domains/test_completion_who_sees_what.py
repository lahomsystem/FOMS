"""완료 목록: 보는 사람에게 남의 주문이 보이지 않는다(협력사 · 시공 기사 · 영업 담당 · 지운 주문)."""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from models import PartnerOrg
from tests.support.completion_answer_seed import add, add_order, add_user, ask, fix_today, login
from tests.support.completion_paths import _load_completion_orders, patch_target


def _fail(day: str, who: str) -> dict:
    """그날 ``who`` 가 시공하러 갔다가 못 했다는 기록."""
    return {"id": f"fail-{day}", "failed_at": f"{day}T01:00:00", "failed_by": who, "reason": "site_issue", "detail": ""}


def _doc(manager: str, worker: str, fails: list[dict]) -> dict:
    """AS 를 한 번 다녀온 주문의 문서."""
    log = [
        {"id": "c1", "ts": "2026-12-15T02:00:00", "by": worker, "type": "completion", "round": 1, "text": "다녀옴"},
        {"id": "v1", "ts": "2026-12-15T03:00:00", "by": "시험사무", "type": "verdict", "round": 1,
         "verdict": "resolved", "text": ""},
    ]
    return {
        "parties": {"manager": {"name": manager}},
        "shipment": {"construction_workers": [worker], "as_log": log},
        "construction_fail_history": fails,
    }


def _house(manager: str, worker: str, fails: list[dict], **columns: Any):
    """이번 주 월요일에 시공한 집 하나."""
    return add_order(
        _doc(manager, worker, fails), manager_name=manager, erp_construction_date="2026-12-14",
        as_axis_status="resolved", **columns,
    )


@pytest.fixture
def world(app, monkeypatch):
    """협력사 둘, 기사 둘, 영업 둘. 두 번째 집에는 첫 번째 사람들이 다녀온 날이 남아 있다."""
    fix_today(monkeypatch)
    monkeypatch.delenv("FOMS_REMAKE_ENABLED", raising=False)
    first_org, second_org = add(PartnerOrg(name="시험협력사가")), add(PartnerOrg(name="시험협력사나"))
    mine = _house("시험영업일", "시험기사일", [_fail("2026-12-15", "시험기사일")], partner_org_id=first_org.id)
    handed_over = [
        _fail("2026-12-15", "시험기사이"),
        _fail("2026-12-14", "시험기사일"),
        _fail("2026-12-11", "inst_one"),
        _fail("2026-12-10", "시험영업일"),
    ]
    other = _house("시험영업이", "시험기사이", handed_over, partner_org_id=second_org.id)
    return {
        "mine": mine.id, "other": other.id, "org": first_org.id,
        "admin": add_user("boss_one", "시험관리자", "CS", role="ADMIN"),
        "installer": add_user("inst_one", "시험기사일", "CONSTRUCTION"),
        "installer2": add_user("inst_two", "시험기사이", "CONSTRUCTION"),
        "sales": add_user("sale_one", "시험영업일", "SALES"),
    }


def _seen(world: dict, body: dict) -> dict:
    """답에서 어느 주문이 보이는지만 뽑는다."""
    names = {world["mine"]: "mine", world["other"]: "other"}
    return {
        "orders": sorted(names[o["id"]] for o in body["orders"]),
        "as_visits": sorted(names[v["order_id"]] for v in body["as_visits"]),
        "work_days": sorted((names[w["order_id"]], w["visit_date"]) for w in body["work_days"]),
        "week_total": body["data"]["week"]["total"],
    }


_EVERYTHING = {
    "orders": ["mine", "other"],
    "as_visits": ["mine", "other"],
    "work_days": [("mine", "2026-12-15"), ("other", "2026-12-10"), ("other", "2026-12-11"),
                  ("other", "2026-12-14"), ("other", "2026-12-15")],
    "week_total": 2,
}
_ONLY_MINE_ORDER = {"orders": ["mine"], "as_visits": ["mine"], "work_days": [("mine", "2026-12-15")], "week_total": 1}
#: 기사는 지금 내 주문에 더해, 넘어간 주문에 내 이름 · 아이디로 남긴 날을 본다.
_INSTALLER_SEES = {
    **_ONLY_MINE_ORDER,
    "work_days": [("mine", "2026-12-15"), ("other", "2026-12-11"), ("other", "2026-12-14")],
}


def test_admin_sees_every_house(client, world) -> None:
    login(client, world["admin"])
    assert _seen(world, ask(client)) == _EVERYTHING


def test_partner_choice_hides_the_other_partner(client, world) -> None:
    login(client, world["admin"])
    assert _seen(world, ask(client, partner_org=world["org"])) == _ONLY_MINE_ORDER


def test_installer_sees_own_house_and_own_past_days(client, world) -> None:
    login(client, world["installer"])
    body = ask(client)
    assert _seen(world, body) == _INSTALLER_SEES
    assert body["data"]["options"] == {"workers": [], "managers": []}


def test_partner_choice_also_limits_installers_past_days(client, world) -> None:
    login(client, world["installer"])
    assert _seen(world, ask(client, partner_org=world["org"])) == _ONLY_MINE_ORDER


def test_second_installer_sees_only_the_second_house(client, world) -> None:
    login(client, world["installer2"])
    seen = _seen(world, ask(client))
    assert seen["orders"] == ["other"]
    assert seen["as_visits"] == ["other"]
    assert {name for name, _day in seen["work_days"]} == {"other"}
    assert seen["week_total"] == 1


def test_sales_sees_own_orders_without_days_by_own_name(client, world) -> None:
    """영업은 이름이 남아 있어도 남의 주문의 날을 보지 못하고, 담당자 고르기 상자도 받지 않는다."""
    login(client, world["sales"])
    body = ask(client)
    assert _seen(world, body) == _ONLY_MINE_ORDER
    assert body["data"]["options"] == {"workers": [], "managers": []}


@pytest.mark.parametrize("who", ["sales", "installer"])
def test_picking_people_does_nothing_for_non_admin(client, world, who) -> None:
    login(client, world[who])
    plain, picked = ask(client), ask(client, worker="시험기사이", manager="시험영업이")
    assert _seen(world, picked) == _seen(world, plain)
    assert picked["data"]["week"] == plain["data"]["week"]
    assert plain["data"]["week"]["total"] == 1


@pytest.mark.parametrize("hidden", [
    {"status": "DELETED"},
    {"deleted_at": "2026-12-15 10:00:00"},
    {"is_erp_order": False},
])
def test_deleted_and_non_erp_orders_never_show(client, world, hidden) -> None:
    _house("시험영업일", "시험기사일", [_fail("2026-12-15", "시험기사일")], **hidden)
    login(client, world["admin"])
    assert _seen(world, ask(client)) == _EVERYTHING


def test_my_orders_newest_are_counted_after_limiting_to_me(client, world, monkeypatch) -> None:
    """한 번에 읽는 줄 수가 차도 남의 새 주문에 밀려 내 주문이 사라지지 않는다."""
    monkeypatch.setattr(*patch_target("_COMPLETION_BROWSE_LIMIT"), 1)
    login(client, world["sales"])
    assert [o["id"] for o in ask(client)["orders"]] == [world["mine"]]


def test_name_written_outside_the_owner_fields_does_not_make_it_mine(client, world) -> None:
    """시공자 칸의 메모에 내 이름이 적혀 있어도 남의 주문은 보이지 않는다."""
    add_order({"shipment": {"construction_workers": [{"name": "시험기사삼", "memo": "시험기사일"}]}})
    login(client, world["installer"])
    assert [o["id"] for o in ask(client)["orders"]] == [world["mine"]]


def test_mine_only_without_a_person_gets_nothing(app, world) -> None:
    assert _load_completion_orders(db_session, current_user=None, mine_only=True) == []
