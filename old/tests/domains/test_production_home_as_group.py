"""생산 첫 화면 날짜 목록 — '지방 상차' · 'AS 제작' 묶음(사장님 2026-12-08 "김소현 같은 AS는 아래 별도 AS제작 카테고리로", "지방 상차도 따로").

되돌리면 실패: 상차 · AS 줄이 '만들 것' 줄 사이에 섞임 · 순서(만들 것 → 지방 상차 → AS 제작) · '만들 것 N' 숫자에서 빠짐 ·
없는데도 머리가 보임 · AS 이면서 상차인 줄이 두 곳에 남 · PC · 태블릿 · 영어 보기.
"""
from __future__ import annotations

import datetime
import re

import pytest

from db import db_session
from models import Order
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login, make_order
from foms.services.datetime_kst import get_today_kst

PLAIN, LOAD, AS_HEAD = "만들 것", "지방 상차", "AS 제작"


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _day() -> str:
    return (get_today_kst() + datetime.timedelta(days=3)).isoformat()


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
