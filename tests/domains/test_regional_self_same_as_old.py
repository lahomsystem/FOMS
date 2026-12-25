"""새 자가실측 주문판 템플릿이 옛 템플릿과 같은 화면을 그리는지 본다.

한 요청 안에서 같은 값으로 둘을 그리고 뼈대(태그 차례 · 글자 · href · id · name · value 들)를 견준다.
모양과 누름을 다는 방법은 새로 바꿨으므로 style · script · on* · data-* · class 는 뼈대에서 보지 않고,
스크립트가 읽는 data-* 와 class 는 따로 견준다.
"""
from __future__ import annotations

import pytest
import time_machine
from bs4 import BeautifulSoup
from flask import render_template

from db import db_session
from foms.web.measurement import dashboard as old
from models import Order
from tests.domains.test_regional_same_as_old import TODAY, _seed_boards
from tests.support.page_bones import bones
from tests.support.session_login import login_new_user

OLD, NEW = "measurement/self_measurement_dashboard.html", "regional/self.html"
URL = "/self_measurement_dashboard"
CHECKS = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload")
#: 스크립트가 값을 읽거나 저장할 때 보는 칸.
WIRED = (".self-measurement-checkbox", ".self-measurement-memo", ".auto-resize-textarea", ".editable-date",
         ".inline-edit", ".memo-toggle-btn", "tr.self-measurement-row")


@pytest.fixture(autouse=True)
def _stopped_clock():
    """로그인부터 화면까지 같은 시각에 돌린다."""
    with time_machine.travel(TODAY, tick=False):
        yield


def _seed_page() -> None:
    """네 묶음에 체크 칸과 도면이 있는 주문 · 없는 주문을 섞는다."""
    _seed_boards()
    orders = db_session.query(Order).filter_by(is_self_measurement=True).order_by(Order.id).all()
    for number, order in enumerate(orders):
        order.blueprint_image_url = "/static/none.png" if number % 2 else None
        order.manager_name = "홍길동" if number % 3 else None
        for place, field in enumerate(CHECKS):
            setattr(order, field, bool(number % 5 == 0 or (number + place) % 2))
    db_session.commit()


def _draw_both(client, monkeypatch, url: str) -> tuple[str, str]:
    """옛 view 로 주소를 열고, 그 view 가 넘긴 값 그대로 옛 템플릿과 새 템플릿을 그려 준다."""
    drawn: list[str] = []

    def _both(template: str, **context) -> str:
        assert template == OLD
        drawn.extend(render_template(name, **context) for name in (OLD, NEW))
        return drawn[0]

    monkeypatch.setattr(old, "render_template", _both)
    monkeypatch.setitem(
        client.application.view_functions, "dashboards.self_measurement_dashboard", old.self_measurement_dashboard)
    assert client.get(url).status_code == 200
    was, now = drawn
    return was, now


def _wired(html: str) -> dict:
    """칸마다 data-* 값을 나온 차례대로 모은다."""
    page = BeautifulSoup(html, "html.parser")
    return {spot: [{key: value for key, value in tag.attrs.items() if key.startswith("data-")}
                   for tag in page.select(spot)] for spot in WIRED}


def test_full_page_has_the_same_bones(client, monkeypatch):
    login_new_user(client, "qa_self", "ADMIN")
    _seed_page()
    was, now = _draw_both(client, monkeypatch, URL)
    page = BeautifulSoup(was, "html.parser")
    assert len(page.select("table")) == 4, "네 묶음에 모두 주문이 있어야 견줄 것이 있다"
    assert bones(now) == bones(was)
    wired = _wired(was)
    assert all(wired.values()) and _wired(now) == wired
    blueprints = [tag["data-regional-blueprint"] for tag in BeautifulSoup(now, "html.parser").select("[data-regional-blueprint]")]
    assert blueprints and [f"openBlueprintViewer({number})" for number in blueprints] == [
        tag["onclick"] for tag in page.select("[onclick^=openBlueprintViewer]")]


@pytest.mark.parametrize("word", ["시험손님1", "없는말"])
def test_found_page_has_the_same_bones(client, monkeypatch, word):
    login_new_user(client, "qa_self", "STAFF")
    _seed_page()
    was, now = _draw_both(client, monkeypatch, f"{URL}?search_query={word}")
    assert bool(BeautifulSoup(was, "html.parser").select("tr.self-measurement-row")) == (word != "없는말")
    assert BeautifulSoup(now, "html.parser").select_one(".self-measurement-dashboard")["data-search-query"] == word
    assert bones(now) == bones(was)


def test_empty_page_has_the_same_bones(client, monkeypatch):
    login_new_user(client, "qa_self", "ADMIN")
    was, now = _draw_both(client, monkeypatch, URL)
    assert "진행 중인 자가실측 주문이 없습니다!" in was
    assert bones(now) == bones(was)
