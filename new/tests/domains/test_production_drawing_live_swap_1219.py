"""생산 판 도면 바로 바뀜(2026-12-19, 주문 6465) — 도면팀이 생산 단계 주문의 도면을 바로 보내면 열린 태블릿 판이 1~2초 안에 새 도면 카드로 바뀐다.

* 받아 오기(30초) 응답의 주문 칸에 지금 확정 도면 key 목록(``dkeys``)이 실려, 신호를 못 받은 태블릿도 같은 길로 따라잡는다.
* 서버는 도면 전달(바로 반영) · 전달 취소 · 확정 뒤 품목 취소 뒤에 ``production_drawing_changed`` 신호(주문 번호만)를 쏜다.
  신호를 못 쏴도(소켓 없음 · 보내기 오류) 전달은 그대로 끝난다.
* 신호 방(``production_floor``)은 서버가 정한 방 하나 — 생산 화면을 볼 수 있는 직원만 든다.
* 화면 쪽 짜임(새 JS 한 쪽 · 받아 오기 · 다시 받기 연결 · 영어 낱말).
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from db import db_session
from foms.services.notifications import realtime_notifications as rt
from foms.services.production.lang_en.common import SCRIPT
from foms.services.production.sync_blocks import drawing_keys
from tests.domains.test_drawing_production_hotfix import (  # noqa: F401 - 고정물(fixture)도 같이 가져온다
    _login,
    _order,
    _send,
    _user,
    people,
    pushes,
)
from tests.domains.test_auth_finance import _make_user
from tests.support import production_words_factory as factory_words

ROOT = Path(__file__).resolve().parents[2]
SYNC = "/api/production/part-marks"
SINCE = "2000-01-01T00:00:00"


def _dkeys(client, oid: int) -> list[str]:
    resp = client.get(SYNC, query_string={"order_ids": str(oid), "since": SINCE})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()["data"]["blocks"][str(oid)]["dkeys"]


class _Spy:
    """실시간 연결 대역 — 보낸 것을 적는다. ``boom`` 이면 보낼 때 오류."""

    def __init__(self, boom: bool = False):
        self.boom = boom
        self.sent: list[tuple[str, dict, str | None]] = []

    def emit(self, event, data=None, room=None, **kw):
        if self.boom:
            raise RuntimeError("redis down")
        self.sent.append((event, data, room))


@pytest.fixture
def spy(app):
    previous = app.config.get("_SOCKETIO_INSTANCE")
    fake = _Spy()
    app.config["_SOCKETIO_INSTANCE"] = fake
    yield fake
    app.config["_SOCKETIO_INSTANCE"] = previous


# --------------------------------------------------------------------------- #
# 받아 오기 응답에 지금 도면 목록
# --------------------------------------------------------------------------- #
def test_sync_response_carries_current_drawing_keys_and_follows_a_replacement(client, people, pushes, spy):
    oid = _order(people.drawer.id, people.sales.id, current=2)
    _login(client, people.prod1)
    before = _dkeys(client, oid)
    assert before == [f"orders/{oid}/drawing_gateway/final1.png", f"orders/{oid}/drawing_gateway/final2.png"]
    _login(client, people.drawer)
    assert _send(client, oid).status_code == 200  # 첫 장을 새 도면으로 바꿔 보냄(바로 반영)
    _login(client, people.prod1)
    after = _dkeys(client, oid)
    assert after != before and after[-1] == f"orders/{oid}/drawing_gateway/final2.png" and len(after) == 2
    assert any(k.endswith("/fix.png") for k in after) and f"orders/{oid}/drawing_gateway/final1.png" not in after


def test_drawing_keys_helper_reads_the_confirmed_list_only():
    assert drawing_keys({}) == []
    assert drawing_keys({"drawing_current_files": [{"key": "k1", "filename": "a.png"}, {"key": "k2", "filename": "b.png"}]}) == ["k1", "k2"]


# --------------------------------------------------------------------------- #
# 신호 보내기
# --------------------------------------------------------------------------- #
def test_hotfix_transfer_sends_the_signal_with_order_id_only(client, people, pushes, spy):
    oid = _order(people.drawer.id, people.sales.id)
    _login(client, people.drawer)
    assert _send(client, oid).status_code == 200
    assert spy.sent == [("production_drawing_changed", {"order_id": oid}, "production_floor")]


def test_transfer_in_drawing_stage_sends_no_signal(client, people, pushes, spy):
    oid = _order(people.drawer.id, people.sales.id, stage="DRAWING", status="TRANSFERRED")
    _login(client, people.drawer)
    _send(client, oid)
    assert spy.sent == []  # 대조군: 생산 · 시공 단계가 아니면 판이 볼 일이 없다


def test_transfer_still_succeeds_when_the_signal_cannot_be_sent(client, people, pushes, app):
    previous = app.config.get("_SOCKETIO_INSTANCE")
    app.config["_SOCKETIO_INSTANCE"] = _Spy(boom=True)
    try:
        oid = _order(people.drawer.id, people.sales.id)
        _login(client, people.drawer)
        res = _send(client, oid)
        assert res.status_code == 200 and res.get_json()["hotfix"] is True
        db_session.expire_all()
        from models import Order

        files = db_session.get(Order, oid).structured_data["drawing_current_files"]
        assert [f["key"].rsplit("/", 1)[-1] for f in files] == ["fix.png"]  # 전달은 끝났다
    finally:
        app.config["_SOCKETIO_INSTANCE"] = previous


def test_signal_function_never_raises_even_when_the_app_config_is_unreadable(monkeypatch):
    class _Broken:
        @property
        def config(self):
            raise RuntimeError("no app")

    monkeypatch.setattr(rt, "current_app", _Broken())
    assert rt.emit_production_drawing_changed(5) is False


def test_emit_without_socketio_returns_false_and_with_spy_returns_true(app):
    previous = app.config.get("_SOCKETIO_INSTANCE")
    try:
        app.config["_SOCKETIO_INSTANCE"] = None
        with app.app_context():
            assert rt.emit_production_drawing_changed(7) is False
        fake = _Spy()
        app.config["_SOCKETIO_INSTANCE"] = fake
        with app.app_context():
            assert rt.emit_production_drawing_changed("7") is True
        assert fake.sent == [("production_drawing_changed", {"order_id": 7}, "production_floor")]
    finally:
        app.config["_SOCKETIO_INSTANCE"] = previous


def test_item_cancel_after_confirm_sends_the_signal_when_a_drawing_leaves(client, spy, monkeypatch):
    from tests.domains.test_production_item_cancel_alarm_1202 import _cancel
    from tests.domains.test_production_item_cancel_tag_1202 import _order as item_order, _user as item_user
    from tests.support.production_floor_alarm_seed import capture, switch_on

    switch_on(monkeypatch)
    capture(monkeypatch)
    sales = item_user("영업서가짜", team="SALES", role="MANAGER")
    oid, _keys = item_order("신호가짜")
    _cancel(client, sales, oid, {"reason": "customer_change"})  # 화장대 품목 + 그 도면이 확정 도면에서 빠진다
    assert ("production_drawing_changed", {"order_id": oid}, "production_floor") in spy.sent


# --------------------------------------------------------------------------- #
# 신호 방 — 생산 화면을 볼 수 있는 직원만
# --------------------------------------------------------------------------- #
def _connect(app, user):
    from tests.security.test_realtime_socket_connect import _connect as connect

    return connect(app, user)


@pytest.fixture
def opened():
    clients = []
    yield clients
    for c in clients:
        if c.is_connected():
            c.disconnect()


def test_only_production_viewers_join_the_floor_room(app, opened):
    from tests.security.test_realtime_socket_connect import _snap

    prod = _snap(_make_user("STAFF", "PRODUCTION"))
    other = _snap(_make_user("STAFF", "MARKETING"))  # 생산 화면 보는 팀 밖
    a, b = _connect(app, prod), _connect(app, other)
    opened += [a, b]
    a.get_received()
    b.get_received()
    a.emit("join_production_floor")
    b.emit("join_production_floor")
    assert [i["args"][0] for i in a.get_received() if i["name"] == "production_floor"] == [{"joined": True}]
    assert [i["args"][0] for i in b.get_received() if i["name"] == "production_floor"] == [{"joined": False}]
    with app.app_context():
        assert rt.emit_production_drawing_changed(41) is True
    got_a = [i["args"][0] for i in a.get_received() if i["name"] == "production_drawing_changed"]
    got_b = [i for i in b.get_received() if i["name"] == "production_drawing_changed"]
    assert got_a == [{"order_id": 41}] and got_b == []  # 대조군: 방 밖은 못 받는다


# --------------------------------------------------------------------------- #
# 화면 쪽 짜임
# --------------------------------------------------------------------------- #
def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_client_files_are_wired_and_pinned():
    live = _read("static/js/production/foms-production-parts-live.js")
    sync = _read("static/js/production/foms-production-parts-sync.js")
    flow = _read("static/js/production/foms-production-flow.js")
    scripts = _read("templates/production/partials/home_scripts.html")
    assert len(live.splitlines()) <= 300
    assert "production_drawing_changed" in live and "join_production_floor" in live and f"T('방금 {factory_words.DRAWING_CHANGED}')" in live
    assert "bound.liveSeen = " in live and "bound.liveSeen(blocks)" in sync and "bound.flowReload = " in flow
    assert "bound.flowReload" in live
    # 새 JS 는 받아 오기 JS 뒤 · 새로 읽기(fresh) JS 앞
    a = scripts.index("foms-production-parts-sync.js")
    b = scripts.index("foms-production-parts-live.js")
    c = scripts.index("foms-production-parts-fresh.js")
    assert a < b < c
    assert "parts-live.js') }}" in scripts


def test_client_keeps_the_badge_per_device_and_in_try_catch():
    live = _read("static/js/production/foms-production-parts-live.js")
    assert "localStorage" in live and live.count("try {") >= 3 and "KEEP_MS" in live
    assert "[data-pp-open]" in live  # 크게 보기를 누르면 지운다
    assert ".style." not in live and "style=" not in live and "setAttribute('style'" not in live  # 인라인 style 안 씀


def test_english_word_for_the_badge_exists():
    assert SCRIPT[f"방금 {factory_words.DRAWING_CHANGED}"] == "Drawing just changed"
