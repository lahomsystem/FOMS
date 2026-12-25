"""새 지방 주문판 템플릿이 옛 템플릿과 같은 화면을 그리는지 본다.

한 요청 안에서 같은 값으로 둘을 그리고 뼈대(태그 차례 · 글자 · href · id · name · value 들)를 견준다.
모양과 누름을 다는 방법은 새로 바꿨으므로 style · script · on* · data-* · class 는 보지 않는다.
"""
from __future__ import annotations

from datetime import datetime

import pytest
import time_machine
from bs4 import BeautifulSoup, Comment, Doctype, NavigableString, Tag
from flask import render_template

from db import db_session
from foms.services.orders import regional_auto_share as ras
from foms.web.measurement import dashboard as old
from models import Order, OrderEvent
from tests.domains.test_regional_same_as_old import TODAY, _add, _seed_boards
from tests.support.session_login import login_new_user

OLD, NEW = "measurement/regional_dashboard.html", "regional/page.html"
URL = "/regional_dashboard"
SECTIONS = ("section-shipping", "section-pending", "section-as", "section-scheduled", "section-completed")
CHECKS = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload",
          "regional_cargo_sent", "regional_construction_info_sent")


@pytest.fixture(autouse=True)
def _stopped_clock():
    """로그인부터 화면까지 같은 시각에 돌린다."""
    with time_machine.travel(TODAY, tick=False):
        yield


def _seed_page() -> None:
    """네 묶음과 상차 예정에 시공 구분 · 체크 칸 · 둘째 공장 표시를 섞고, 보냄 표시와 빠진 주문도 넣는다."""
    _seed_boards()
    orders = db_session.query(Order).filter_by(is_regional=True).order_by(Order.id).all()
    for number, order in enumerate(orders):
        order.construction_type = ("협력사 시공", "하우드 시공", None)[number % 3]
        for place, field in enumerate(CHECKS):
            setattr(order, field, bool((number + place) % 2))
        if order.is_erp_order:
            order.structured_data = {**order.structured_data, "flags": {"factory2": True}}
            status = ("sent", "failed", "in_flight")[number % 3]
            db_session.add(OrderEvent(order_id=order.id, event_type=ras.EVENT_SHARE, payload={
                "kind": "bundle", "status": status, "round_at": "2026-12-06T10:00:00"}))
    _add(900, status="RECEIVED", is_regional=False, address="부산 해운대구 1", created_at=datetime(2026, 12, 15))
    db_session.commit()


def _kept(name: str) -> bool:
    return name not in ("style", "class") and not name.startswith(("on", "data-"))


def _bones(html: str) -> list:
    """태그의 여닫음과 글자를 나온 차례대로 늘어놓는다. 이어진 빈칸은 하나로 본다."""
    page = BeautifulSoup(html, "html.parser")
    for gone in page.select("style, script, link[rel~=stylesheet]"):
        gone.decompose()
    bones: list = []

    def _walk(node: Tag) -> None:
        for child in node.children:
            if isinstance(child, Tag):
                bones.append((child.name, {key: value for key, value in child.attrs.items() if _kept(key)}))
                _walk(child)
                bones.append(f"</{child.name}>")
            elif isinstance(child, NavigableString) and not isinstance(child, (Comment, Doctype)):
                if text := " ".join(child.split()):
                    bones.append(text)

    _walk(page)
    return bones


def _draw_both(client, monkeypatch, url: str) -> tuple[str, str]:
    """옛 view 로 주소를 열고, 그 view 가 넘긴 값 그대로 옛 템플릿과 새 템플릿을 그려 준다."""
    drawn: list[str] = []

    def _both(template: str, **context) -> str:
        assert template == OLD
        drawn.extend(render_template(name, **context) for name in (OLD, NEW))
        return drawn[0]

    monkeypatch.setattr(old, "render_template", _both)
    monkeypatch.setitem(client.application.view_functions, "dashboards.regional_dashboard", old.regional_dashboard)
    assert client.get(url).status_code == 200
    was, now = drawn
    return was, now


def test_full_page_has_the_same_bones(client, monkeypatch):
    """묶음마다 협력사 주문(단계가 가장 많다)이 있고, 빠진 주문도 나온 화면을 견준다."""
    login_new_user(client, "qa_board", "ADMIN")
    _seed_page()
    was, now = _draw_both(client, monkeypatch, f"{URL}?missing=1")
    page = BeautifulSoup(was, "html.parser")
    for section in SECTIONS:
        assert page.select(f'#{section} tr[data-construction-type="협력사 시공"]'), section
    assert page.select(".badge .fa-industry") and page.select(".js-regional-share-open")
    assert "시험손님900" in page.get_text()
    assert _bones(now) == _bones(was)


@pytest.mark.parametrize("word", ["시험손님1", "없는말"])
def test_found_page_has_the_same_bones(client, monkeypatch, word):
    login_new_user(client, "qa_board", "STAFF")
    _seed_page()
    was, now = _draw_both(client, monkeypatch, f"{URL}?search_query={word}")
    page = BeautifulSoup(was, "html.parser")
    assert page.select_one('input[name="search_query"]')["value"] == word
    assert bool(page.select("tr.construction-row")) == (word != "없는말")
    assert _bones(now) == _bones(was)


def test_empty_page_has_the_same_bones(client, monkeypatch):
    login_new_user(client, "qa_board", "ADMIN")
    was, now = _draw_both(client, monkeypatch, URL)
    assert "진행 중인 지방 주문이 없습니다!" in was
    assert _bones(now) == _bones(was)
