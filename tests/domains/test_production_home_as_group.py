"""생산 첫 화면 날짜 목록 — '지방 상차' · 'AS 제작' 묶음(사장님 2026-12-08 "김소현 같은 AS는 아래 별도 AS제작 카테고리로", "지방 상차도 따로").

되돌리면 실패: 상차 · AS 줄이 '만들 것' 줄 사이에 섞임 · 순서(만들 것 → 지방 상차 → AS 제작) · '만들 것 N' 숫자에서 빠짐 ·
없는데도 머리가 보임 · AS 이면서 상차인 줄이 두 곳에 남 · PC · 태블릿 · 영어 보기.
아래쪽은 'AS · 영업/택배' 묶음(사장님 2026-12-28).
"""
from __future__ import annotations

import datetime
import re
import time

import pytest

from db import db_session
from models import Order, OrderScheduleDate, User
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login, make_order
from tests.support.production_floor_paths import swap
from tests.support.query_count import count_queries_only
from foms.services.datetime_kst import get_today_kst
from foms.services.production import lang
from foms.services.production.as_delivery_rows import Handed, read_handed
from foms.services.production.revisit_rows import build_revisit_rows, read_revisit_rows
from foms.services.production.ship_dates import PANE_LATER, PANE_NONE, PANE_PAST, PANE_RECENT
from foms.services.production_home_days import production_home_days

PLAIN, LOAD, AS_HEAD = "만들 것", "지방 상차", "AS 제작"


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _day(offset: int = 3) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).isoformat()


def _order(name: str, *, load: bool = False, as_: bool = False) -> int:
    day = _day()
    seed = make_order(1, extra={"schedule": {"construction": {"date": day}}})
    order = db_session.get(Order, seed.id)
    order.customer_name = name
    if load:
        order.is_regional, order.shipping_scheduled_date = True, day
    if as_:
        order.status = "AS_RECEIVED"
    db_session.commit()
    return seed.id


def _html(client, cookies, extra: str = "") -> str:
    login(client, factory_user("박반장", lead=True))
    set_cookies(client, cookies)
    return client.get(f"{HOME}?day={_day()}{extra}").get_data(as_text=True)


def _pos(html: str, oid: int) -> int:
    marks = (f'data-foms-home-dayrow="{oid}"', f'data-oid="{oid}"', f'/orders/{oid}')
    hits = [html.find(m) for m in marks if html.find(m) >= 0]
    assert hits, oid
    return min(hits)


@pytest.mark.parametrize("cookies", [PC, TABLET], ids=["pc", "tablet"])
def test_load_and_as_rows_go_under_their_own_heads_in_order(client, cohort, cookies):
    plain, load, as_, both = (_order("일반고객"), _order("상차고객", load=True), _order("김소현", as_=True),
                              _order("상차AS", load=True, as_=True))
    html = _html(client, cookies)
    assert html.count(AS_HEAD) == 1 and html.count(LOAD) >= 1
    h_load, h_as = html.index(f">{LOAD}"), html.index(f">{AS_HEAD}")
    assert _pos(html, plain) < h_load < _pos(html, load) < h_as  # 만들 것 → 지방 상차 → AS 제작
    assert h_as < _pos(html, as_) and h_as < _pos(html, both)  # AS 이면서 상차인 줄은 AS 제작 쪽 한 번만
    assert html.count(f'data-foms-home-dayrow="{both}"') == 1
    assert "만들 것 4" in html.replace("<small>", "").replace("</small>", "")  # 숫자에 전부 센다


@pytest.mark.parametrize("cookies", [PC, TABLET], ids=["pc", "tablet"])
def test_make_count_includes_as_and_load(client, cohort, cookies):
    _order("일반고객"), _order("김소현", as_=True), _order("상차고객", load=True)
    html = _html(client, cookies)
    assert "만들 것 3" in html


@pytest.mark.parametrize("cookies", [PC, TABLET], ids=["pc", "tablet"])
def test_only_as_keeps_make_head_and_no_extra_heads_when_none(client, cohort, cookies):
    plain = _order("일반고객")
    html = _html(client, cookies)
    assert AS_HEAD not in html and f">{LOAD}" not in html and _pos(html, plain) > 0
    _order("김소현", as_=True)
    html = _html(client, cookies)
    assert AS_HEAD in html and f">{LOAD}" not in html and "만들 것 2" in html


@pytest.mark.parametrize("cookies", [PC, TABLET], ids=["pc", "tablet"])
def test_only_as_and_load_still_has_make_head(client, cohort, cookies):
    _order("김소현", as_=True), _order("상차고객", load=True)
    html = _html(client, cookies)
    assert html.index("만들 것 2") < html.index(f">{LOAD}") < html.index(f">{AS_HEAD}")


@pytest.mark.parametrize("cookies", [PC, TABLET], ids=["pc", "tablet"])
def test_english_heads(client, cohort, monkeypatch, cookies):
    from foms.services.production import lang
    from tests.domains.test_production_lang_date import _set_lang

    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    _order("김소현", as_=True), _order("상차고객", load=True)
    person = factory_user("박반장", lead=True)
    _set_lang(person.id, "en")
    login(client, person)
    set_cookies(client, cookies)
    html = client.get(f"{HOME}?day={_day()}").get_data(as_text=True)
    heads = re.findall(r'<h3 class="fph-pane__g is-(?:load|asmake)">(.*?)</h3>', html)
    assert 'lang="en"' in html and [h.split(" <small>")[0] for h in heads] == ["Loading", "AS jobs"], heads


# ── 'AS · 영업/택배' 묶음(사장님 2026-12-28 "AS 영업 택배 섹션을 별도 만들어서") ──
# 전달을 마치지 않은 영업/택배 AS 는 전달하는 날(실측 주문의 지금 실측일) 장에, 날이 없으면 날짜 장마다 선다. 숫자 밖이다.

DV_TODAY = datetime.date(2026, 12, 28)
DV_DAY = datetime.date(2026, 12, 30)
DV_HEAD = "is-asdelivery"
PC_EDIT = {**PC, "foms_prod_edit": str(int(time.time()))}
DONE_YESTERDAY = {"type": "production", "done": True, "round": 1, "cycle_id": "c1", "by": "한생산", "ts": "2026-12-27T03:00:00"}


def _dv_sd(*, link=None, method=None, axis="RECEIVED", flag=True, log=()) -> dict:
    shipment = {"as_log": list(log), "sales_delivery": flag}
    if link is not None:
        shipment["sales_delivery_link"] = {"ref_order_id": 900, "ref_manager": "강가상", "status": "assigned", **link}
    if method:
        shipment["sales_delivery_method"] = method
    return {"workflow": {"stage": "COMPLETED"}, "shipment": shipment,
            "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": [{"from": "NONE", "to": axis}]}]}}


def _dv_order(sd=None, *, oid=6195, visits=(), construction=(), stage="COMPLETED") -> Order:
    order = Order(id=oid, customer_name=f"손님{oid}", product="정리장 옷봉", status="AS_RECEIVED", erp_stage_code=stage)
    order.structured_data = sd or _dv_sd()
    order.schedule_dates = ([OrderScheduleDate(kind="as_visit", date=str(d)) for d in visits]
                            + [OrderScheduleDate(kind="construction", date=str(d)) for d in construction])
    return order


def _dv_rows(*orders, day=None) -> list[dict]:
    handed = {o.id: Handed(day, "강가상") for o in orders} if day else None
    return build_revisit_rows(orders, DV_TODAY, sep_map={}, handed=handed)


def _dv_panes(rows) -> dict[str, list[int]]:
    days = production_home_days([], DV_TODAY, None, revisit_rows=rows)
    return {b["key"]: [r["id"] for r in b["as_delivery_rows"]] for b in days["panes"]}


# ── 고르기 ──────────────────────────────────────────────────────────

def test_delivery_open_delivery_without_drawing_is_listed_only_in_its_own_group():
    rows = _dv_rows(_dv_order())
    assert [(r["id"], r["as_delivery"], bool(r.get("as_nodate"))) for r in rows] == [(6195, True, False)]


@pytest.mark.parametrize("sd", [_dv_sd(flag=False), _dv_sd(axis="COMPLETED"), _dv_sd(link={"status": "delivered"})],
                         ids=["not-delivery", "as-closed", "delivered"])
def test_delivery_others_are_not_listed(sd):
    assert _dv_rows(_dv_order(sd)) == []


@pytest.mark.parametrize("sd, day, word, who, nobody", [
    (_dv_sd(link={}), DV_DAY, "", "강가상", False),
    (_dv_sd(), None, "전달일 미정", "", True),
    (_dv_sd(method="parcel"), None, "택배", "", False),
], ids=["assigned", "unassigned", "parcel"])
def test_delivery_row_says_when_and_who(sd, day, word, who, nobody):
    (row,) = _dv_rows(_dv_order(sd), day=day)
    assert (row["build_day"], row["due_none"], row["hand_who"], row["hand_none"]) == (day, word, who, nobody)
    assert row["pc_due"]["md"] == (word or "12/30 (수)")


# ── 자리 · 숫자 ─────────────────────────────────────────────────────

def test_delivery_dated_row_stands_on_its_day_only():
    panes = _dv_panes(_dv_rows(_dv_order(_dv_sd(link={})), day=DV_DAY))
    assert [key for key, ids in panes.items() if ids] == [DV_DAY.isoformat()]


@pytest.mark.parametrize("day, key", [(DV_TODAY, PANE_RECENT), (DV_TODAY - datetime.timedelta(days=3), PANE_RECENT),
                                      (DV_TODAY + datetime.timedelta(days=40), PANE_LATER)], ids=["today", "recent", "later"])
def test_delivery_today_past_week_and_far_days(day, key):
    panes = _dv_panes(_dv_rows(_dv_order(_dv_sd(link={})), day=day))
    assert [k for k, ids in panes.items() if ids] == [key]


@pytest.mark.parametrize("sd, day", [(_dv_sd(), None), (_dv_sd(method="parcel"), None), (_dv_sd(link={}), DV_TODAY - datetime.timedelta(days=20))],
                         ids=["unassigned", "parcel", "long-overdue"])
def test_delivery_row_without_a_pane_of_its_own_stands_on_every_day(sd, day):
    panes = _dv_panes(_dv_rows(_dv_order(sd), day=day))
    for key in (PANE_RECENT, PANE_LATER, PANE_PAST, PANE_NONE):
        assert panes.pop(key) == [], key
    assert panes and all(ids == [6195] for ids in panes.values())


def test_delivery_visit_date_is_used_when_nobody_is_assigned():
    panes = _dv_panes(_dv_rows(_dv_order(visits=[DV_DAY])))
    assert [key for key, ids in panes.items() if ids] == [DV_DAY.isoformat()]


def test_delivery_finished_dated_row_stays_and_every_day_row_leaves_next_day():
    (dated,) = _dv_rows(_dv_order(_dv_sd(link={}, log=[DONE_YESTERDAY])), day=DV_DAY)
    assert dated["as_done"]["by"] == "한생산"
    assert _dv_rows(_dv_order(_dv_sd(log=[DONE_YESTERDAY]))) == []


def test_delivery_order_already_standing_that_day_is_not_repeated():
    make = {"id": 6195, "home_view": "prod", "home_stage": "재단", "ship_days": [DV_DAY], "ship_due": DV_DAY, "build_day": DV_DAY,
            "ship_kind": "시공", "structured_data": {}, "home_steps": [], "customer_name": "손님", "v3_product_label": "장롱"}
    days = production_home_days([make], DV_TODAY, None, revisit_rows=_dv_rows(_dv_order()))
    panes = {b["key"]: [r["id"] for r in b["as_delivery_rows"]] for b in days["panes"]}
    assert panes[DV_DAY.isoformat()] == [] and panes["2026-12-31"] == [6195]


def test_delivery_group_changes_no_number_and_no_first_pane():
    def numbers(rows):
        days = production_home_days([], DV_TODAY, None, revisit_rows=rows)
        keys = ("key", "total", "whole", "ship", "load", "sep", "as_visit", "make", "ship_head", "tags", "arrival")
        return days["selected"], [[str(b[k]) for k in keys] for b in days["panes"]]

    assert numbers(_dv_rows(_dv_order(_dv_sd(link={})), _dv_order(oid=5843), day=DV_DAY)) == numbers([])


# ── 읽기 · 화면 ─────────────────────────────────────────────────────

def _dv_save(sd, *, name, status="AS_RECEIVED", **cols) -> int:
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="Seoul",
                  product="정리장 옷봉", status=status, is_erp_order=True, erp_stage_code=cols.pop("stage", "COMPLETED"),
                  structured_data={**sd, "parties": {"customer": {"name": name}}}, **cols)
    db_session.add(order)
    db_session.commit()
    return order.id


def _measured(day: str, **cols) -> int:
    return _dv_save({"workflow": {"stage": "MEASURE"}, "schedule": {"measurement": {"date": day}}}, name="신가상",
                    status="RECEIVED", stage="MEASURE", **cols)


def _open(client, cookies) -> None:
    login(client, factory_user("박반장", lead=True))
    set_cookies(client, cookies)


def _pane(client, day: str) -> str:
    return client.get(f"{HOME}?day={day}").get_data(as_text=True)


def _dv_group(html: str) -> str:
    start = html.find(DV_HEAD)
    assert start >= 0
    end = html.find("<h3", start)
    return html[start:end if end > 0 else html.find("</section>", start)]


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_delivery_screen_shows_assigned_on_its_day_and_unassigned_everywhere(client, cohort, monkeypatch, cookies):
    swap(monkeypatch, "as_factory_text", lambda sd: "오른쪽 문짝이 바닥에 닿음")
    # 배정할 때 적어 둔 날이 아니라 실측 주문의 지금 실측일에 선다
    oid = _dv_save(_dv_sd(link={"ref_order_id": _measured(_day()), "ref_date": _day(5)}), name="정가상")
    free = _dv_save(_dv_sd(), name="오가상")
    _open(client, cookies)
    group = _dv_group(_pane(client, _day()))
    text = " ".join(re.sub(r"<[^>]+>", " ", group.split(">", 1)[1]).split())
    assert text.startswith("AS · 영업/택배 2 전달일에 보이고, 날짜가 없으면 매일 보입니다")
    assert group.index(f'data-foms-home-revisit="{oid}"') < group.index(f'data-foms-home-revisit="{free}"')
    for part in ("정가상", "정리장 옷봉", "강가상", "오른쪽 문짝이 바닥에 닿음", "AS 도면 없음", "전달일 미정", "전달 담당 미정", "AS 생산 완료"):
        assert part in group, part
    assert "AS 기사" not in group and "시공일 없음" not in group
    other = _dv_group(_pane(client, _day(5)))
    assert f'data-foms-home-revisit="{oid}"' not in other and f'data-foms-home-revisit="{free}"' in other
    assert client.get(f"/erp/production/sheet/{oid}").status_code == 200


def test_delivery_tablet_calls_the_day_handover(client, cohort):
    _dv_save(_dv_sd(link={"ref_order_id": _measured(_day())}), name="정가상")
    _open(client, TABLET)
    group = _dv_group(_pane(client, _day()))
    assert "<i>전달</i><b>" in group and "<i>시공</i>" not in group


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_delivery_done_button_works_for_delivery(client, cohort, cookies):
    oid = _dv_save(_dv_sd(), name="정가상")
    _open(client, cookies)
    assert client.post(f"/api/orders/{oid}/production/as-done", json={"done": True}).get_json()["success"] is True
    assert "✓ 생산 완료" in _dv_group(_pane(client, _day()))


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_delivery_english_screen(client, cohort, monkeypatch, cookies):
    _dv_save(_dv_sd(link={"ref_order_id": _measured(_day())}), name="Kim")
    _dv_save(_dv_sd(), name="Lee")
    _dv_save(_dv_sd(method="parcel"), name="Park")
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead = factory_user("박반장", lead=True)
    db_session.get(User, lead.id).production_lang = "en"
    db_session.commit()
    login(client, lead)
    set_cookies(client, cookies)
    group = _dv_group(_pane(client, _day()))
    text = " ".join(re.sub(r"<[^>]+>", " ", group.split(">", 1)[1]).split())
    assert text.startswith("AS · Sales / parcel 3 Shown on the handover day")
    for word in ("미정", "전달", "택배"):
        assert word not in group, word


def test_delivery_deleted_measure_order_leaves_day_empty(client):
    user = factory_user("박반장", lead=True)
    ref = _measured(_day(), deleted_at=datetime.datetime(2026, 12, 1))
    order = db_session.get(Order, _dv_save(_dv_sd(link={"ref_order_id": ref}), name="정가상"))
    assert read_handed(db_session, user, [order]) == {order.id: Handed(None, "강가상")}


def test_delivery_query_count_does_not_grow_with_orders(client):
    user, today = factory_user("박반장", lead=True), get_today_kst()
    _dv_save(_dv_sd(link={"ref_order_id": _measured(_day())}), name="정가상")
    read = lambda: read_revisit_rows(db_session, user, today)  # noqa: E731
    one = count_queries_only(read)
    for n in range(4):
        _dv_save(_dv_sd(link={"ref_order_id": _measured(_day(n + 1))}), name=f"손님{n}")
    assert count_queries_only(read) == one
    assert len([r for r in read() if r.get("as_delivery")]) == 5


def test_delivery_freelancer_does_not_see_other_orders_day(client, monkeypatch):
    from foms.services.production import as_delivery_rows as rows

    order = db_session.get(Order, _dv_save(_dv_sd(link={"ref_order_id": _measured(_day())}), name="정가상"))
    monkeypatch.setattr(rows, "production_home_mine_only", lambda user: True)
    monkeypatch.setattr(rows, "user_can_read_order", lambda user, target: False)
    assert read_handed(db_session, None, [order]) == {}


def test_new_code_reads_the_same_day(client):
    from foms.areas.production_floor.service.as_delivery_rows import read_handed as read_new

    user = factory_user("박반장", lead=True)
    refs = [_measured(_day()), _measured(_day(3), deleted_at=datetime.datetime(2026, 12, 1))]
    orders = [db_session.get(Order, _dv_save(_dv_sd(link={"ref_order_id": ref}), name=f"손님{ref}")) for ref in refs]
    old = read_handed(db_session, user, orders)
    assert [tuple(h) for h in old.values()] == [tuple(h) for h in read_new(db_session, user, orders).values()]
    assert old[orders[0].id].day.isoformat() == _day()
