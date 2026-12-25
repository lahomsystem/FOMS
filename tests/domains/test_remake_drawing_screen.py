"""재시공 — 도면 작업실 화면(칩 · 카드)과 반장 알림 잇기. 설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §4 · §6.

고정하는 것: 스위치가 꺼지면 칩 · 카드가 없다 · 칩은 '재시공 접수'(RECEIVED) 1건 이상일 때만 · 카드 세 칸과 두 단추 ·
도면 고치는 중이면 단추 대신 안내 · 고친 장 전달로 공장으로 넘어가면 반장 ERP 알림(실패해도 전달은 그대로) · 기록 한 줄.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import inspect
from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from foms.api.drawing import erp_orders_drawing as transfer_api
from foms.services.notifications import remake_notice
from foms.services.order_event_display import format_timeline_description, generate_change_description
from foms.services.orders import remake_state as rs
from tests.support.drawing_workbench_paths import remake_chip
from models import Notification, Order, User
from tests.domains.test_remake_api import _login, _order, _post, _register, _remake_on  # noqa: F401 - 스위치 픽스처
from tests.support.drawing_handoff_paths import notify_remake_to_factory
from tests.support.asset_urls import asset_url_call
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache_runtime  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
DETAIL = "/x/{id}"


def _b4_on(monkeypatch, uid: int) -> None:
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_ENABLED", "true")
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_COHORT", str(uid))


def _detail(client, oid: int) -> str:
    res = client.get(f"/erp/drawing-workbench/{oid}")
    assert res.status_code == 200
    return res.get_data(as_text=True)


def _erp_orders():
    return db_session.query(Order).filter(Order.is_erp_order.is_(True))


# ── 칩 ───────────────────────────────────────────────────
def test_chip_counts_only_received(client) -> None:
    _login(client)
    assert remake_chip(_erp_orders(), DETAIL) is None  # 음성 대조군: 0건이면 칩 없음
    first, second, fixing = _order(), _order(), _order()
    for oid in (first, second, fixing):
        _register(client, oid)
    _post(client, fixing, "/decide", {"route": "fix"})
    chip = remake_chip(_erp_orders(), DETAIL)
    assert chip["count"] == 2 and chip["href"] == f"/x/{first}"
    assert [it["id"] for it in chip["items"]] == [first, second]  # 두 주문 모두 목록에 — 칩 숫자와 같다(12-21)
    assert chip["items"][1]["href"] == f"/x/{second}"


def test_chip_is_none_when_switch_off(client, monkeypatch) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    monkeypatch.setenv(rs.FLAG, "false")
    assert remake_chip(_erp_orders(), DETAIL) is None
    assert remake_chip(None, DETAIL) is None


def test_board_shows_chip_only_with_switch(client, monkeypatch) -> None:
    user = _login(client)
    _b4_on(monkeypatch, user.id)
    oid = _order()
    _register(client, oid)
    html = client.get("/erp/drawing-workbench").get_data(as_text=True)
    assert "data-b4-remake" in html and "재시공 접수 <b>1</b>" in html
    assert f"/erp/drawing-workbench/{oid}" in html and "workbench-remake.css" in html
    oid2 = _order()
    _register(client, oid2)
    two = client.get("/erp/drawing-workbench").get_data(as_text=True)
    assert "재시공 접수 <b>2</b>" in two and "b4-remake-dd" in two  # 2건이면 눌러서 고르는 목록
    assert f"/erp/drawing-workbench/{oid}" in two and f"/erp/drawing-workbench/{oid2}" in two
    monkeypatch.setenv(rs.FLAG, "false")
    off = client.get("/erp/drawing-workbench").get_data(as_text=True)
    assert "data-b4-remake" not in off and "workbench-remake.css" not in off


# ── 카드 ─────────────────────────────────────────────────
def test_detail_card_has_three_cells_and_two_buttons(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    html = _detail(client, oid)
    assert 'id="rmk-card"' in html and "재시공 1회" in html and "가짜고객 고객 · 가짜장" in html
    assert "가짜 붙박이장 (1200)" in html and "제작 잘못" in html and "설치함" in html and "“가짜 흠집”" in html
    assert 'data-rmk-route="factory"' in html and 'data-rmk-route="fix"' in html
    assert "도면 그대로 공장으로" in html and "이 장 도면 고치기" in html and "확정 도면" in html
    assert 'data-fix-reason="drawing"' in html  # 기사님 까닭이 제작 잘못이면 고치기는 '도면 잘못'으로


def test_detail_card_after_fix_shows_state_without_buttons(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    _post(client, oid, "/decide", {"route": "fix", "decided_reason": "drawing"})
    html = _detail(client, oid)
    assert "도면 고치는 중" in html and 'data-rmk-route=' not in html


def test_detail_card_hidden_when_factory_or_switch_off(client, monkeypatch) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    monkeypatch.setenv(rs.FLAG, "false")
    assert 'id="rmk-card"' not in _detail(client, oid)
    monkeypatch.setenv(rs.FLAG, "true")
    _post(client, oid, "/decide", {"route": "factory", "decided_reason": "make"})
    assert 'id="rmk-card"' not in _detail(client, oid)  # 공장 차례면 도면팀 카드는 내려간다


def test_assets_are_external() -> None:
    card = (ROOT / "templates/drawing/partials/workbench_remake_card.html").read_text(encoding="utf-8")
    assert "style=" not in card
    assert asset_url_call("js/drawing/workbench-remake.js") in card
    assert asset_url_call("css/contexts/drawing/workbench-remake.css") in card
    js = (ROOT / "static/js/drawing/workbench-remake.js").read_text(encoding="utf-8")
    assert "jQuery" not in js and "$(" not in js and "data.success" in js and "catch (e)" in js
    assert len(js.splitlines()) < 300
    css = (ROOT / "static/css/contexts/drawing/workbench-remake.css").read_text(encoding="utf-8")
    sizes = [ln for ln in css.splitlines() if "font-size" in ln]
    assert sizes and all("var(--foms-fs, 1)" in ln for ln in sizes)


# ── 반장 알림 ────────────────────────────────────────────
def _lead() -> int:
    user = User(username="remake-lead", password=generate_password_hash("pw"), role="STAFF", team="PRODUCTION",
                name="가짜반장", is_active=True, production_lead=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def test_to_factory_notice_goes_to_lead(client) -> None:
    _login(client)
    lead_id = _lead()
    oid = _order()
    _register(client, oid)
    _post(client, oid, "/decide", {"route": "fix"})
    order = db_session.get(Order, oid)
    notify_remake_to_factory(db_session, order, None)
    rows = db_session.query(Notification).filter_by(order_id=oid, notification_type=remake_notice.TYPE_TO_FACTORY).all()
    assert [r.target_user_id for r in rows] == [lead_id]
    assert "재시공 1회 가짜 붙박이장: 공장으로 넘어갔습니다" in rows[0].message
    assert not [r for r in rows if r.target_team == remake_notice.EXCLUDED_TEAM]  # 시공팀은 받지 않는다


def test_to_factory_notice_failure_is_swallowed(monkeypatch) -> None:
    def boom(*_a, **_k):
        raise RuntimeError("notice down")

    monkeypatch.setattr(remake_notice, "notify", boom)
    notify_remake_to_factory(db_session, Order(id=1, structured_data={}), None)  # 예외가 나오지 않는다


def test_transfer_calls_notice_after_commit_only_when_handed_to_factory() -> None:
    src = inspect.getsource(transfer_api.perform_drawing_transfer)
    commit = src.index("db.commit()")
    hook = src.index("_notify_remake_to_factory(")
    assert commit < hook and "fix_result.get('remake_to_factory')" in src[commit:hook]


# ── 기록 한 줄 ───────────────────────────────────────────
def test_history_line_for_remake_register() -> None:
    payload = {"no": 1, "items": ["상부장 2번"], "reason": "make", "photo_count": 3}
    assert generate_change_description("REMAKE_REGISTERED", "", "", "", payload) == "재시공 1회 — 상부장 2번 · 제작 잘못 · 사진 3장"
    assert format_timeline_description("REMAKE_REGISTERED", payload) == "재시공 1회 — 상부장 2번 · 제작 잘못 · 사진 3장"
    short = {"no": 2, "items": ["신발장"], "reason": "unknown"}
    assert generate_change_description("REMAKE_REGISTERED", "", "", "", short) == "재시공 2회 — 신발장 · 모름"
    assert "공장으로" in generate_change_description("REMAKE_DECIDED", "", "", "", {"route": "factory"})
