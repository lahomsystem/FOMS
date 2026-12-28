"""완료 탭 [재시공] 칸(사장님 2026-12-21 "재시공도 완료 탭에 띄워줘야 해 > 다만 AS, 재시공 등 완전 완료가 아닌건 별도 탭으로 나눠 줘").

질문 창 답 "[끝남]에서 빼고 새 칸" — 탭은 [오늘 · 끝남 · AS · 재시공](영업은 [이번 주 · AS · 재시공 · 끝남]).
- 재시공이 열린 주문(``remake_status``)은 단계와 상관없이 목록에 실리고, 가야 할 AS 처럼 시공일이 지나도 늘 최근 쪽이다.
- 줄마다 ``remake``(상태 · 한글 상태 말 · 장 이름 · 재방문 날)가 붙는다. 재시공이 없는 시공 중 주문은 안 나온다(대조군).
- 시공팀은 자기 집 재시공만 본다.
이름 · 번호는 모두 가짜다.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import remake_state as rs
from models import Order, User

ROOT = Path(__file__).resolve().parents[2]
_WORKER = "가짜기사갑"
_OTHER_WORKER = "가짜기사을"
_SALES = "가짜영업병"


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _user(username: str, *, role: str, team: str, name: str) -> None:
    db_session.add(User(username=username, password=generate_password_hash("pw"), role=role, team=team, name=name))
    db_session.commit()


def _login(client, username: str) -> None:
    client.post("/login", data={"username": username, "password": "pw"}, follow_redirects=True)


def _order(name: str, *, remake: str | None, worker: str = _WORKER, days_ago: int = 40,
           visit: str = "") -> Order:
    day = (get_today_kst() - datetime.timedelta(days=days_ago)).isoformat()
    sd = {
        "workflow": {"stage": "CONSTRUCTION"},
        "parties": {"customer": {"name": name}, "manager": {"name": _SALES}},
        "shipment": {"construction_workers": [worker]},
        "schedule": {"construction": {"date": day}},
        "items": [{"product_name": "가짜 붙박이장", "quantity": 1}],
    }
    if remake:
        sd["remake"] = {"current_cycle_id": "c1", "cycles": [{
            "cycle_id": "c1", "no": 1, "status": remake,
            "items": [{"ref": "idx:0", "name": "가짜 붙박이장"}],
            "visit": {"date": visit, "workers": []},
        }]}
    order = Order(
        received_date="2026-11-01", customer_name=name, phone="010-0000-0000", address="가짜시 가짜로 1",
        product="붙박이장", status="CONSTRUCTION", erp_stage_code="CONSTRUCTION", manager_name=_SALES,
        is_erp_order=True, erp_construction_date=day, remake_status=remake, structured_data=sd,
    )
    db_session.add(order)
    db_session.flush()
    return order


def _rows(client, **params) -> dict[int, dict]:
    res = client.get("/api/orders/completion", query_string=params)
    data = res.get_json()
    assert res.status_code == 200 and data["success"], data
    return {row["id"]: row for row in data["orders"]}


def test_open_remake_is_listed_recent_even_after_30_days(client, app):
    with app.app_context():
        _user("rmk_boss", role="ADMIN", team="CS", name="가짜관리자")
        visit = (get_today_kst() + datetime.timedelta(days=3)).isoformat()
        open_one = _order("가상재시공", remake=rs.DRAWING_FIX, visit=visit)
        plain = _order("가상시공중", remake=None, days_ago=2)
        db_session.commit()
        _login(client, "rmk_boss")
        recent = _rows(client, period="recent")
        older = _rows(client, period="older")
        assert open_one.id in recent and open_one.id not in older  # 시공일 40일 전이어도 늘 최근 쪽
        assert plain.id not in recent and plain.id not in older  # 재시공 없는 시공 중 주문은 완료 탭에 없다
        remake = recent[open_one.id]["remake"]
        assert remake["status"] == rs.DRAWING_FIX and remake["label"] == "도면 고치는 중"
        assert remake["items_text"] == "가짜 붙박이장"
        assert remake["visit_date"] == visit and remake["visit_label"]


def test_remake_rows_are_hidden_when_switch_is_off(client, app, monkeypatch):
    with app.app_context():
        _user("rmk_boss3", role="ADMIN", team="CS", name="가짜관리자셋")
        open_one = _order("가상재시공끔", remake=rs.RECEIVED)
        db_session.commit()
        _login(client, "rmk_boss3")
        monkeypatch.setenv(rs.FLAG, "false")
        assert open_one.id not in _rows(client, period="recent")


def test_field_sees_only_own_remake(client, app):
    with app.app_context():
        _user("rmk_field", role="STAFF", team="CONSTRUCTION", name=_WORKER)
        mine = _order("가상내재시공", remake=rs.RECEIVED)
        others = _order("가상남재시공", remake=rs.MAKING, worker=_OTHER_WORKER)
        db_session.commit()
        _login(client, "rmk_field")
        rows = _rows(client, period="recent", mine="0")
        assert mine.id in rows and others.id not in rows
        assert rows[mine.id]["remake"]["label"] == "접수"
        assert rows[mine.id]["remake"]["visit_date"] == "" and rows[mine.id]["remake"]["visit_label"] == ""


def test_tabs_have_remake_for_field_and_sales() -> None:
    body = (ROOT / "templates/cs/partials/completion_dashboard_body.html").read_text(encoding="utf-8")
    assert "[('week', '이번 주'), ('as', 'AS'), ('remake', '재시공'), ('done', '끝남')] if cmp_view == 'sales'" in body
    assert "else [('today', '오늘'), ('done', '끝남'), ('as', 'AS'), ('remake', '재시공')]" in body
    scripts = (ROOT / "templates/cs/partials/completion_scripts.html").read_text(encoding="utf-8")
    assert scripts.index("completion-remake.js") < scripts.index("completion-feed.js")


def _tab_keys(html: str) -> list[str]:
    box = html[html.index("data-cmp-tabs>"):]
    return re.findall(r'data-tab="(\w+)"', box[:box.index("</div>")])


def test_tabs_render_remake_on_phone_page(app):
    with app.app_context():
        _user("rmk_field2", role="STAFF", team="CONSTRUCTION", name=_WORKER)
        _user("rmk_sales2", role="STAFF", team="SALES", name=_SALES)
        field, sales = app.test_client(), app.test_client()
        _login(field, "rmk_field2")
        _login(sales, "rmk_sales2")
        field_html = field.get("/erp/completion").get_data(as_text=True)
        sales_html = sales.get("/erp/completion").get_data(as_text=True)
        assert 'data-completion-view="field"' in field_html and 'data-completion-view="sales"' in sales_html
        assert _tab_keys(field_html) == ["today", "done", "as", "remake"]
        assert _tab_keys(sales_html) == ["week", "as", "remake", "done"]


def test_done_tab_leaves_out_open_as_and_remake() -> None:
    feed = (ROOT / "static/js/cs/completion-feed.js").read_text(encoding="utf-8")
    assert "function isDone(o) { return !!DONE[o.status] && !o.remake; }" in feed
    assert "state.tab === 'remake'" in feed and len(feed.splitlines()) < 300
    remake = (ROOT / "static/js/cs/completion-remake.js").read_text(encoding="utf-8")
    assert "foms-cmp-chip is-remake" in remake and "진행 중인 재시공이 없습니다" in remake
    css = (ROOT / "static/css/components/foms-completion-field.css").read_text(encoding="utf-8")
    assert ".foms-cmp-chip.is-remake" in css and "repeat(4, minmax(0, 1fr))" in css


def test_remake_visible_on_pc_and_above_as_for_boss() -> None:
    """사장님 12-21 운영 확인: PC 완료 화면에 재시공이 없었고, 관리자 폰은 AS 58건 맨 아래에 묻혔다."""
    desk = (ROOT / "static/js/cs/completion-desk.js").read_text(encoding="utf-8")
    assert "['remake', '재시공', asFilter(all, 'remake').length]" in desk
    assert "if (key === 'remake') return (ns.remakeList ? ns.remakeList() : []).filter(matches);" in desk
    assert "o.remake ? ns.remakeChip(o)" in desk and len(desk.splitlines()) < 300
    feed = (ROOT / "static/js/cs/completion-feed.js").read_text(encoding="utf-8")
    boss = feed[feed.index("function bossHtml()"):feed.index("function renderPhone()")]
    assert boss.index("ns.remakeHtml('boss')") < boss.index("ns.secHead('AS'")
    assert "(view !== 'boss' && ns.remakeHtml ? ns.remakeHtml(view, state.tab) : '')" in feed
