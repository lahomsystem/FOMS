"""생산 탭 날짜 장 'AS · 날짜 미정' 묶음(설계서 ``docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md`` 5절 · 시안 ④).

* 고르기: 열린 AS · 잡힌 방문일 없음 · 최신 차수 도면을 보냄(보냄 · 확인함) · 지금 AS 건의 차수 · [AS 생산 완료] 전이거나 오늘 누름.
* 자리: 날짜별 장의 AS 묶음 바로 아래만. 지난 7일 · 그 뒤 · 지난 출고일 · 출고일 없음 장에는 없다.
* 숫자: 띠 · 출고 · AS · 만들 것 어디에도 안 든다. 조회 횟수도 늘지 않는다.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import datetime
import re
import time

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production import lang, revisit_rows as rr
from foms.services.production.as_nodate_rows import is_nodate_as
from foms.services.production.as_production_done import with_production_done
from foms.services.production.revisit_rows import build_revisit_rows, read_revisit_rows
from foms.services.production.ship_dates import PANE_LATER, PANE_NONE, PANE_PAST, PANE_RECENT
from foms.services.production_home_days import PRODUCTION_HOME_STRIP_DAYS, production_home_days
from models import Order, OrderScheduleDate, User
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_floor_paths import swap
from tests.support.production_part_claim_seed import login
from tests.support.query_count import count_queries, count_queries_only

TODAY = datetime.date(2026, 12, 24)
DAY = datetime.date(2026, 12, 28)
KEY = DAY.isoformat()
HEAD = "is-asnodate"
PC_EDIT = {**PC, "foms_prod_edit": str(int(time.time()))}


def _round(status="TRANSFERRED", *, rid="r1", files=1, cycle_id="c1") -> dict:
    return {"round_id": rid, "no": 1, "status": status, "cycle_id": cycle_id, "history": [],
            "files": [{"key": f"orders/x/{rid}-{i}.png", "filename": f"{i}.png"} for i in range(files)]}


def _sd(*rounds, cycle="c1", axis="RECEIVED", visit="", stage="COMPLETED", current=None) -> dict:
    """열린 AS 건 + AS 도면 차수. 평평한 키는 쓰기 길(as_drawing._sync_flat_status)처럼 열린 차수, 없으면 마지막 차수."""
    rounds = list(rounds or (_round(),))
    live = [r for r in rounds if r["status"] not in ("CONFIRMED", "CANCELLED")]
    cur = current or (live[-1]["round_id"] if live else None)
    flat = next((r for r in rounds if r["round_id"] == cur), rounds[-1])["status"]
    sd = {"workflow": {"stage": stage}, "as_drawing": {"rounds": rounds, "current_round_id": cur}, "as_drawing_status": flat,
          "as_lifecycle": {"current_cycle_id": cycle, "cycles": [
              {"cycle_id": cycle, "transitions": [{"from": "NONE", "to": axis}]}]},
          "shipment": {"as_log": [], "main_installers": ["고동일"]}}
    if visit:
        sd["schedule"] = {"as_visit": {"date": visit}}
    return sd


def _order(sd=None, *, oid=2418, status="AS_RECEIVED", stage="COMPLETED", visits=(), construction=()) -> Order:
    order = Order(id=oid, customer_name=f"손님{oid}", product="붙박이장 문짝", status=status, erp_stage_code=stage)
    order.structured_data = sd or _sd()
    order.schedule_dates = ([OrderScheduleDate(kind="as_visit", date=str(d)) for d in visits]
                            + [OrderScheduleDate(kind="construction", date=str(d)) for d in construction])
    return order


def _ago(days: int) -> datetime.date:
    return TODAY - datetime.timedelta(days=days)


def _rows(*orders) -> list[dict]:
    return build_revisit_rows(orders, TODAY, sep_map={})


def _nodate_ids(*orders) -> list[int]:
    return [r["id"] for r in _rows(*orders) if r.get("as_nodate")]


# ── 고르기 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("sd", [
    _sd(_round("TRANSFERRED")),
    _sd(_round("CONFIRMED")),
    _sd(_round(cycle_id=None)),  # 건 번호가 없는 옛 차수 = 지금 건의 것
    _sd(_round("CONFIRMED"), _round("CANCELLED", rid="r2", files=0)),  # 뒤 차수를 그만둬도 앞 도면은 살아 있다
    _sd(_round("CONFIRMED"), _round("TRANSFERRED", rid="r2")),
    _sd(axis="IN_PROGRESS"),
], ids=["sent", "confirmed", "no-cycle-id", "later-cancelled", "second-round", "in-progress"])
def test_sent_drawing_without_visit_is_listed(sd):
    assert _nodate_ids(_order(sd)) == [2418]


@pytest.mark.parametrize("sd", [
    _sd(_round("WAITING", files=0)),
    _sd(_round("IN_PROGRESS")),
    _sd(_round("RETURNED")),  # 수정 요청됨 — 다시 보낼 때까지 뺀다
    _sd(_round("CANCELLED")),
    _sd(_round(files=0)),
    _sd(_round("CONFIRMED"), _round("WAITING", rid="r2", files=0)),  # 새 차수를 그리는 중
    _sd(_round(cycle_id="c0")),  # 지난 AS 건의 도면
    _sd(axis="COMPLETED"),
], ids=["waiting", "drawing", "returned", "cancelled", "no-file", "new-round-open", "other-cycle", "as-closed"])
def test_not_ready_drawing_or_closed_as_is_not_listed(sd):
    assert _nodate_ids(_order(sd)) == []


def test_non_as_status_and_sales_delivery_are_not_listed():
    assert _nodate_ids(_order(status="COMPLETED")) == []
    delivery = _sd()
    delivery["shipment"]["sales_delivery"] = True
    assert _nodate_ids(_order(delivery)) == []  # AS 줄과 같은 규칙 — 영업/택배 전달 건


def test_production_done_leaves_and_undo_returns():
    sd = _sd()
    sd["shipment"]["as_log"] = [{"type": "production", "done": True, "round": 1, "cycle_id": "c1", "by": "한생산"}]
    assert _nodate_ids(_order(sd)) == []
    undone = copy.deepcopy(sd)
    undone["shipment"]["as_log"].append({"type": "production", "done": False, "round": 1, "cycle_id": "c1", "by": "한생산"})
    assert _nodate_ids(_order(undone)) == [2418]


@pytest.mark.parametrize("ts, stays", [
    ("2026-12-23T14:59:59", False), ("2026-12-23T15:00:00", True), ("2026-12-24T14:59:59", True)],
    ids=["yesterday-last-second", "today-first-second", "today-last-second"])
def test_production_done_stays_until_the_day_ends(ts, stays):
    """누른 그날(한국 날짜)은 '생산 완료'로 남아 [취소]할 수 있고, 다음 날 빠진다. 적힌 때는 UTC 다."""
    sd = _sd()
    sd["shipment"]["as_log"] = [{"type": "production", "done": True, "round": 1, "cycle_id": "c1", "by": "한생산", "ts": ts}]
    rows = [r for r in _rows(_order(sd)) if r.get("as_nodate")]
    assert [r["as_done"]["by"] for r in rows] == (["한생산"] if stays else [])


@pytest.mark.parametrize("sent_at, status, back", [
    ("2026-12-23T05:00:01", "TRANSFERRED", True), ("2026-12-23T05:00:01", "CONFIRMED", True),
    ("2026-12-23T04:59:59", "TRANSFERRED", False), ("2026-12-23T05:00:01", "CANCELLED", False), ("", "TRANSFERRED", False)])
def test_new_drawing_after_production_done_comes_back(sent_at, status, back):
    """[AS 생산 완료] 뒤에 보낸 새 도면은 다시 나오고 단추도 다시 눌린다. 먼저 보낸 것 · 그만둔 차수는 완료를 풀지 않는다."""
    second = {**_round(status, rid="r2"), "history": [{"action": "TRANSFER", "at": sent_at}]}
    sd = _sd(_round("CONFIRMED"), second)
    sd["shipment"]["as_log"] = [{"type": "production", "done": True, "round": 1, "cycle_id": "c1", "by": "한생산",
                                 "ts": "2026-12-23T05:00:00"}]
    assert _nodate_ids(_order(sd)) == ([2418] if back else [])
    dated = [r for r in _rows(_order(sd, visits=(DAY,))) if not r.get("as_nodate")]
    assert [r["as_done"] is None for r in dated] == [back]  # 방문일이 있는 줄도 같은 규칙
    assert (with_production_done(sd, None, True) is not None) is back


@pytest.mark.parametrize("day", [TODAY, DAY, TODAY + datetime.timedelta(days=40), _ago(3)], ids=["today", "strip", "later", "recent"])
def test_order_with_visit_stands_once_as_dated_row(day):
    rows = _rows(_order(visits=[day]))
    assert [(r["build_day"], bool(r.get("as_nodate"))) for r in rows] == [(day, False)]


def test_only_old_visit_or_past_construction_is_no_date():
    assert _nodate_ids(_order(visits=[_ago(20)])) == [2418]  # 지난 7일 장에도 안 서던 주문
    assert _nodate_ids(_order(construction=[_ago(3)])) == [2418]  # 본 시공일은 방문일이 아니다
    assert is_nodate_as(_order(), TODAY, {DAY}) is False


# ── 자리 · 숫자 ─────────────────────────────────────────────────────

def _numbers(days: dict) -> list[tuple]:
    keys = ("total", "whole", "ship", "load", "sep", "as_visit", "make", "ship_head", "tags", "arrival")
    return [tuple(str(b[k]) for k in ("key", *keys)) for b in days["panes"]]


def test_group_is_on_day_panes_only_and_changes_no_number():
    dated = _order(oid=2391, visits=[DAY])
    base = production_home_days([], TODAY, KEY, revisit_rows=_rows(dated))
    days = production_home_days([], TODAY, KEY, revisit_rows=_rows(dated, _order(oid=2405), _order()))
    panes = {b["key"]: b for b in days["panes"]}
    for key in (PANE_RECENT, PANE_LATER, PANE_PAST, PANE_NONE):
        assert panes.pop(key)["as_nodate_rows"] == [], key
    assert len(panes) == PRODUCTION_HOME_STRIP_DAYS
    for key, pane in panes.items():
        assert [r["id"] for r in pane["as_nodate_rows"]] == [2418, 2405], key  # AS · 출고가 0건인 날도
    assert [r["id"] for r in panes[KEY]["as_rows"]] == [2391]
    assert _numbers(days) == _numbers(base)


def test_group_alone_does_not_move_first_pane():
    days = production_home_days([], TODAY, None, revisit_rows=_rows(_order()))
    empty = production_home_days([], TODAY, None)
    assert days["selected"] == empty["selected"] and days["auto"] is True


def test_order_already_on_that_pane_is_not_repeated():
    make = {"id": 2418, "home_view": "prod", "home_stage": "재단", "ship_days": [DAY], "ship_due": DAY, "build_day": DAY,
            "ship_kind": "시공", "structured_data": {}, "home_steps": [], "customer_name": "손님", "v3_product_label": "장롱"}
    days = production_home_days([make], TODAY, KEY, revisit_rows=_rows(_order()))
    panes = {b["key"]: b for b in days["panes"]}
    assert panes[KEY]["as_nodate_rows"] == []
    assert [r["id"] for r in panes["2026-12-29"]["as_nodate_rows"]] == [2418]


# ── 화면 ────────────────────────────────────────────────────────────

@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    swap(monkeypatch, "as_factory_text", lambda sd: "오른쪽 문짝이 바닥에 닿음")


def _day(offset=2) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).isoformat()


def _seed(sd=None, *, name="정가상", **cols) -> int:
    sd = {**(sd or _sd()), "parties": {"customer": {"name": name}}}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="Seoul",
                  product="붙박이장 문짝", status="AS_RECEIVED", is_erp_order=True, erp_stage_code="COMPLETED",
                  structured_data=sd, **cols)
    db_session.add(order)
    db_session.commit()
    return order.id


def _set_visit(oid: int, day: str) -> None:
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["schedule"] = {"as_visit": {"date": day}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _open(client, cookies) -> None:
    login(client, factory_user("박반장", lead=True))
    set_cookies(client, cookies)


def _pane(client, day=None, view="") -> str:
    return client.get(f"/erp/production/home?day={day or _day()}{view}").get_data(as_text=True)


def _group(html: str) -> str:
    """'날짜 미정' 머리부터 다음 묶음 머리(또는 장 끝)까지."""
    start = html.find(HEAD)
    assert start >= 0
    end = html.find("<h3", start)
    return html[start:end if end > 0 else html.find("</section>", start)]


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_screen_shows_group_under_as_with_row_like_mockup(client, cohort, cookies):
    dated = _seed(_sd(visit=_day()), name="오가상")
    oid = _seed(_sd(_round(files=2)))
    _open(client, cookies)
    html = _pane(client)
    assert html.index("is-asvisit") < html.index(HEAD)
    group = _group(html)
    text = " ".join(re.sub(r"<[^>]+>", " ", group.split(">", 1)[1]).split())
    assert text.startswith("AS · 날짜 미정 1 방문일이 잡히면 그 날짜로 옮겨집니다")
    assert f'data-foms-home-revisit="{oid}"' in group and f'data-foms-home-revisit="{dated}"' not in group
    assert re.search(r'is-none"[^>]*><b>날짜 미정</b></span>', group) and "시공일 없음" not in group
    for part in ("정가상", "붙박이장 문짝", "AS 도면 1", "AS 도면 2", "AS 기사 미정", "오른쪽 문짝이 바닥에 닿음", 'class="fph-asdone"', "AS 생산 완료"):
        assert part in group, part


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_day_without_shipping_still_shows_group_and_other_panes_do_not(client, cohort, cookies):
    _seed()
    _open(client, cookies)
    assert "이 날은 출고가 없어요." in _pane(client, _day(5)) and HEAD in _pane(client, _day(5))
    assert HEAD in _pane(client, _day(5), "&view=day")  # 날짜를 바꿀 때 받는 조각
    for key in (PANE_RECENT, PANE_LATER, PANE_PAST, PANE_NONE):
        assert HEAD not in _pane(client, key), key


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_done_without_date_then_visit_moves_row_as_done(client, cohort, cookies):
    oid = _seed()
    _open(client, cookies)
    url = f"/api/orders/{oid}/production/as-done"
    assert client.post(url, json={"done": True}).get_json()["success"] is True
    group = _group(_pane(client))  # 화면을 새로 열어도 그날은 남아 있어 취소할 수 있다
    assert f'data-foms-home-revisit="{oid}"' in group and "✓ 생산 완료" in group and "취소</button>" in group and "fph-asdone\"" not in group
    assert client.post(url, json={"done": False}).get_json()["data"]["as_done"] is None
    assert f'data-foms-home-revisit="{oid}"' in _group(_pane(client))
    client.post(url, json={"done": True})
    _set_visit(oid, _day())
    html = _pane(client)
    assert HEAD not in html and f'data-foms-home-revisit="{oid}"' in html and "✓ 생산 완료" in html


def test_visit_date_moves_row_and_sheet_opens_without_date(client, cohort):
    oid = _seed()
    _open(client, TABLET)
    href = re.search(rf'data-foms-home-revisit="{oid}"><a class="fph-rv__go" href="([^"]+)"', _group(_pane(client))).group(1)
    sheet = client.get(href)
    assert sheet.status_code == 200 and "정가상" in sheet.get_data(as_text=True)
    _set_visit(oid, _day())
    assert HEAD not in _pane(client) and f'data-foms-home-revisit="{oid}"' in _pane(client)
    assert HEAD not in _pane(client, _day(3)) and f'data-foms-home-revisit="{oid}"' not in _pane(client, _day(3))


@pytest.mark.parametrize("cookies", [TABLET, PC_EDIT], ids=["tablet-phone", "pc"])
def test_english_screen(client, cohort, monkeypatch, cookies):
    _seed()
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead = factory_user("박반장", lead=True)
    db_session.get(User, lead.id).production_lang = "en"
    db_session.commit()
    login(client, lead)
    set_cookies(client, cookies)
    group = _group(_pane(client))
    text = " ".join(re.sub(r"<[^>]+>", " ", group.split(">", 1)[1]).split())
    assert text.startswith("AS · To do (no date) 1 Moves to that date once the visit is set")
    assert "<b>To do (no date)</b>" in group and "미정" not in group


# ── 읽기 ────────────────────────────────────────────────────────────

def test_read_narrows_in_sql_and_skips_deleted(client):
    today = get_today_kst()
    user = factory_user("박반장", lead=True)
    oid = _seed()
    later_cancelled = _seed(_sd(_round("CONFIRMED"), _round("CANCELLED", rid="r2", files=0)))
    returned = _seed(_sd(_round("RETURNED")))
    gone = _seed(deleted_at=datetime.datetime(2026, 12, 1))
    found = {o.id for o in rr.revisit_candidates(db_session, user, today)}
    assert {oid, later_cancelled} <= found and returned not in found and gone not in found
    rows = read_revisit_rows(db_session, user, today)
    assert [r["id"] for r in rows if r.get("as_nodate")] == [later_cancelled, oid]


def test_query_count_same_for_one_or_many(client, cohort):
    user = factory_user("박반장", lead=True)
    today = get_today_kst()
    _seed(_sd(visit=_day()))
    read = lambda: read_revisit_rows(db_session, user, today)  # noqa: E731
    base = count_queries_only(read)  # AS 줄이 있는 지금 그대로(후보 1 + 사무실 AS 도면 1)
    _seed()
    assert count_queries_only(read) == base
    _open(client, TABLET)
    _pane(client)
    _, one = count_queries(lambda: _pane(client))
    for _ in range(5):
        _seed()
    html, many = count_queries(lambda: _pane(client))
    assert many <= one and "날짜 미정</b>" in html
