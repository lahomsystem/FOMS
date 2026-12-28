"""생산 탭 날짜 장 'AS · 영업/택배' 묶음(사장님 2026-12-28 "생산 탭 > AS 영업 택배 섹션을 별도 만들어서").

* 고르기: 열린 AS · 영업/택배로 나눔 · 전달을 마치지 않음. AS 도면이 없어도 선다.
* 자리: 전달하는 날(실측 주문의 지금 실측일) 장. 날이 없거나 택배면 날짜 장마다.
* 숫자: 띠 · 출고 · AS · 만들 것 어디에도 안 든다.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
import time

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import lang
from foms.services.production.as_delivery_rows import Handed, read_handed
from foms.services.production.revisit_rows import build_revisit_rows, read_revisit_rows
from foms.services.production.ship_dates import PANE_LATER, PANE_NONE, PANE_PAST, PANE_RECENT
from foms.services.production_home_days import production_home_days
from models import Order, OrderScheduleDate, User
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_floor_paths import swap
from tests.support.production_part_claim_seed import login
from tests.support.query_count import count_queries_only

TODAY = datetime.date(2026, 12, 28)
DAY = datetime.date(2026, 12, 30)
HEAD = "is-asdelivery"
PC_EDIT = {**PC, "foms_prod_edit": str(int(time.time()))}
DONE_YESTERDAY = {"type": "production", "done": True, "round": 1, "cycle_id": "c1", "by": "한생산", "ts": "2026-12-27T03:00:00"}


def _sd(*, link=None, method=None, axis="RECEIVED", flag=True, log=()) -> dict:
    shipment = {"as_log": list(log), "sales_delivery": flag}
    if link is not None:
        shipment["sales_delivery_link"] = {"ref_order_id": 900, "ref_manager": "강가상", "status": "assigned", **link}
    if method:
        shipment["sales_delivery_method"] = method
    return {"workflow": {"stage": "COMPLETED"}, "shipment": shipment,
            "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": [{"from": "NONE", "to": axis}]}]}}


def _order(sd=None, *, oid=6195, visits=(), construction=(), stage="COMPLETED") -> Order:
    order = Order(id=oid, customer_name=f"손님{oid}", product="정리장 옷봉", status="AS_RECEIVED", erp_stage_code=stage)
    order.structured_data = sd or _sd()
    order.schedule_dates = ([OrderScheduleDate(kind="as_visit", date=str(d)) for d in visits]
                            + [OrderScheduleDate(kind="construction", date=str(d)) for d in construction])
    return order


def _rows(*orders, day=None) -> list[dict]:
    handed = {o.id: Handed(day, "강가상") for o in orders} if day else None
    return build_revisit_rows(orders, TODAY, sep_map={}, handed=handed)


def _panes(rows) -> dict[str, list[int]]:
    days = production_home_days([], TODAY, None, revisit_rows=rows)
    return {b["key"]: [r["id"] for r in b["as_delivery_rows"]] for b in days["panes"]}


# ── 고르기 ──────────────────────────────────────────────────────────

def test_open_delivery_without_drawing_is_listed_only_in_its_own_group():
    rows = _rows(_order())
    assert [(r["id"], r["as_delivery"], bool(r.get("as_nodate"))) for r in rows] == [(6195, True, False)]


@pytest.mark.parametrize("sd", [_sd(flag=False), _sd(axis="COMPLETED"), _sd(link={"status": "delivered"})],
                         ids=["not-delivery", "as-closed", "delivered"])
def test_others_are_not_listed(sd):
    assert _rows(_order(sd)) == []


@pytest.mark.parametrize("sd, day, word, who, nobody", [
    (_sd(link={}), DAY, "", "강가상", False),
    (_sd(), None, "전달일 미정", "", True),
    (_sd(method="parcel"), None, "택배", "", False),
], ids=["assigned", "unassigned", "parcel"])
def test_row_says_when_and_who(sd, day, word, who, nobody):
    (row,) = _rows(_order(sd), day=day)
    assert (row["build_day"], row["due_none"], row["hand_who"], row["hand_none"]) == (day, word, who, nobody)
    assert row["pc_due"]["md"] == (word or "12/30 (수)")


# ── 자리 · 숫자 ─────────────────────────────────────────────────────

def test_dated_row_stands_on_its_day_only():
    panes = _panes(_rows(_order(_sd(link={})), day=DAY))
    assert [key for key, ids in panes.items() if ids] == [DAY.isoformat()]


@pytest.mark.parametrize("day, key", [(TODAY, PANE_RECENT), (TODAY - datetime.timedelta(days=3), PANE_RECENT),
                                      (TODAY + datetime.timedelta(days=40), PANE_LATER)], ids=["today", "recent", "later"])
def test_today_past_week_and_far_days(day, key):
    panes = _panes(_rows(_order(_sd(link={})), day=day))
    assert [k for k, ids in panes.items() if ids] == [key]


@pytest.mark.parametrize("sd, day", [(_sd(), None), (_sd(method="parcel"), None), (_sd(link={}), TODAY - datetime.timedelta(days=20))],
                         ids=["unassigned", "parcel", "long-overdue"])
def test_row_without_a_pane_of_its_own_stands_on_every_day(sd, day):
    panes = _panes(_rows(_order(sd), day=day))
    for key in (PANE_RECENT, PANE_LATER, PANE_PAST, PANE_NONE):
        assert panes.pop(key) == [], key
    assert panes and all(ids == [6195] for ids in panes.values())


def test_visit_date_is_used_when_nobody_is_assigned():
    panes = _panes(_rows(_order(visits=[DAY])))
    assert [key for key, ids in panes.items() if ids] == [DAY.isoformat()]


def test_finished_dated_row_stays_and_every_day_row_leaves_next_day():
    (dated,) = _rows(_order(_sd(link={}, log=[DONE_YESTERDAY])), day=DAY)
    assert dated["as_done"]["by"] == "한생산"
    assert _rows(_order(_sd(log=[DONE_YESTERDAY]))) == []


def test_order_already_standing_that_day_is_not_repeated():
    make = {"id": 6195, "home_view": "prod", "home_stage": "재단", "ship_days": [DAY], "ship_due": DAY, "build_day": DAY,
            "ship_kind": "시공", "structured_data": {}, "home_steps": [], "customer_name": "손님", "v3_product_label": "장롱"}
    days = production_home_days([make], TODAY, None, revisit_rows=_rows(_order()))
    panes = {b["key"]: [r["id"] for r in b["as_delivery_rows"]] for b in days["panes"]}
    assert panes[DAY.isoformat()] == [] and panes["2026-12-31"] == [6195]


def test_group_changes_no_number_and_no_first_pane():
    def numbers(rows):
        days = production_home_days([], TODAY, None, revisit_rows=rows)
        keys = ("key", "total", "whole", "ship", "load", "sep", "as_visit", "make", "ship_head", "tags", "arrival")
        return days["selected"], [[str(b[k]) for k in keys] for b in days["panes"]]

    assert numbers(_rows(_order(_sd(link={})), _order(oid=5843), day=DAY)) == numbers([])


# ── 읽기 · 화면 ─────────────────────────────────────────────────────

@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    swap(monkeypatch, "as_factory_text", lambda sd: "옷봉 출고 누락")


def _day(offset=2) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).isoformat()


def _save(sd, *, name, status="AS_RECEIVED", **cols) -> int:
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="Seoul",
                  product="정리장 옷봉", status=status, is_erp_order=True, erp_stage_code=cols.pop("stage", "COMPLETED"),
                  structured_data={**sd, "parties": {"customer": {"name": name}}}, **cols)
    db_session.add(order)
    db_session.commit()
    return order.id


def _measured(day: str, **cols) -> int:
    return _save({"workflow": {"stage": "MEASURE"}, "schedule": {"measurement": {"date": day}}}, name="신가상",
                 status="RECEIVED", stage="MEASURE", **cols)


def _pane(client, day) -> str:
    return client.get(f"/erp/production/home?day={day}").get_data(as_text=True)


def _group(html: str) -> str:
    start = html.find(HEAD)
    assert start >= 0
    end = html.find("<h3", start)
    return html[start:end if end > 0 else html.find("</section>", start)]


def _open(client, cookies) -> None:
    login(client, factory_user("박반장", lead=True))
    set_cookies(client, cookies)


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_screen_shows_assigned_on_its_day_and_unassigned_everywhere(client, cohort, cookies):
    # 배정할 때 적어 둔 날이 아니라 실측 주문의 지금 실측일에 선다
    oid = _save(_sd(link={"ref_order_id": _measured(_day()), "ref_date": _day(5)}), name="정가상")
    free = _save(_sd(), name="오가상")
    _open(client, cookies)
    group = _group(_pane(client, _day()))
    text = " ".join(re.sub(r"<[^>]+>", " ", group.split(">", 1)[1]).split())
    assert text.startswith("AS · 영업/택배 2 전달일에 보이고, 날짜가 없으면 매일 보입니다")
    assert group.index(f'data-foms-home-revisit="{oid}"') < group.index(f'data-foms-home-revisit="{free}"')
    for part in ("정가상", "정리장 옷봉", "강가상", "옷봉 출고 누락", "AS 도면 없음", "전달일 미정", "전달 담당 미정", "AS 생산 완료"):
        assert part in group, part
    assert "AS 기사" not in group and "시공일 없음" not in group
    other = _group(_pane(client, _day(5)))
    assert f'data-foms-home-revisit="{oid}"' not in other and f'data-foms-home-revisit="{free}"' in other
    assert client.get(f"/erp/production/sheet/{oid}").status_code == 200


def test_tablet_calls_the_day_handover(client, cohort):
    _save(_sd(link={"ref_order_id": _measured(_day())}), name="정가상")
    _open(client, TABLET)
    group = _group(_pane(client, _day()))
    assert "<i>전달</i><b>" in group and "<i>시공</i>" not in group


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_done_button_works_for_delivery(client, cohort, cookies):
    oid = _save(_sd(), name="정가상")
    _open(client, cookies)
    assert client.post(f"/api/orders/{oid}/production/as-done", json={"done": True}).get_json()["success"] is True
    assert "✓ 생산 완료" in _group(_pane(client, _day()))


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_english_screen(client, cohort, monkeypatch, cookies):
    _save(_sd(link={"ref_order_id": _measured(_day())}), name="Kim")
    _save(_sd(), name="Lee")
    _save(_sd(method="parcel"), name="Park")
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead = factory_user("박반장", lead=True)
    db_session.get(User, lead.id).production_lang = "en"
    db_session.commit()
    login(client, lead)
    set_cookies(client, cookies)
    group = _group(_pane(client, _day()))
    text = " ".join(re.sub(r"<[^>]+>", " ", group.split(">", 1)[1]).split())
    assert text.startswith("AS · Sales / parcel 3 Shown on the handover day")
    for word in ("미정", "전달", "택배"):
        assert word not in group, word


def test_deleted_measure_order_leaves_day_empty(client):
    user = factory_user("박반장", lead=True)
    ref = _measured(_day(), deleted_at=datetime.datetime(2026, 12, 1))
    order = db_session.get(Order, _save(_sd(link={"ref_order_id": ref}), name="정가상"))
    assert read_handed(db_session, user, [order]) == {order.id: Handed(None, "강가상")}


def test_query_count_does_not_grow_with_orders(client):
    user, today = factory_user("박반장", lead=True), get_today_kst()
    _save(_sd(link={"ref_order_id": _measured(_day())}), name="정가상")
    read = lambda: read_revisit_rows(db_session, user, today)  # noqa: E731
    one = count_queries_only(read)
    for n in range(4):
        _save(_sd(link={"ref_order_id": _measured(_day(n + 1))}), name=f"손님{n}")
    assert count_queries_only(read) == one
    assert len([r for r in read() if r.get("as_delivery")]) == 5


def test_freelancer_does_not_see_other_orders_day(client, monkeypatch):
    from foms.services.production import as_delivery_rows as rows

    order = db_session.get(Order, _save(_sd(link={"ref_order_id": _measured(_day())}), name="정가상"))
    monkeypatch.setattr(rows, "production_home_mine_only", lambda user: True)
    monkeypatch.setattr(rows, "user_can_read_order", lambda user, target: False)
    assert read_handed(db_session, None, [order]) == {}


def test_new_code_reads_the_same_day(client):
    from foms.areas.production_floor.service.as_delivery_rows import read_handed as read_new

    user = factory_user("박반장", lead=True)
    refs = [_measured(_day()), _measured(_day(3), deleted_at=datetime.datetime(2026, 12, 1))]
    orders = [db_session.get(Order, _save(_sd(link={"ref_order_id": ref}), name=f"손님{ref}")) for ref in refs]
    old = read_handed(db_session, user, orders)
    assert [tuple(h) for h in old.values()] == [tuple(h) for h in read_new(db_session, user, orders).values()]
    assert old[orders[0].id].day.isoformat() == _day()
