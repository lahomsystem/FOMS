"""시공 탭 모든 단계의 취소(사장님 2026-12-22 "시공 탭 관련 모든 단계에 되돌아갈수 있는 취소 버튼도 만들어놔").

여섯 단추마다 누름 → 취소 → 다시 누름이 되고 취소한 뒤 주문 값이 누르기 전과 같은지 본다.
누가 · 언제까지("본인은 그날, 사무실은 언제든")와 막는 경우, 취소 알림 받는 곳도 본다. 이름 · 주소는 지어낸 값이다.
"""
from __future__ import annotations

import copy
from datetime import timedelta

import pytest
from sqlalchemy.orm.attributes import flag_modified

import foms.api.cs.as_construction_push as push_module
from db import db_session
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.datetime_kst import get_today_kst
from foms.areas.order_rules.service.board_state import construction_display_stage as new_shown_stage
from foms.services.orders.board_state_display import construction_display_stage as shown_stage
from foms.services.orders.state_axes import read_as_status, read_logistics, read_main_stage
from models import InstallerPayStatement, Order, OrderEvent, SecurityLog, User
from tests.domains.test_as_installer_done_api import _assign
from tests.domains.test_item_construction_done_api import (  # noqa: F401 - visit_history 는 픽스처
    UID_A, _attempts, _complete, _fresh, _login, _make_order, _seed_evidence, _start, visit_history)
from tests.support.construction_work_paths import patch_target, undo_view
from tests.support.partner_portal_paths import event_lines as _event_lines

pytestmark = pytest.mark.usefixtures("visit_history")
SCREEN = {"source_screen": "erp_construction_dashboard"}


@pytest.fixture(autouse=True)
def told(monkeypatch):
    """채널톡 · 알림을 가짜로 바꾼다(실제 발송 금지)."""
    calls: dict[str, list] = {"as_room": [], "done": [], "partner": []}

    def register_push(db, payload, actor, **_kw):
        order = db.get(Order, payload["order_id"])
        sd = copy.deepcopy(order.structured_data)
        sd[push_module.PUSH_HISTORY_KEY] = {
            "pushed": True, "as_cycle_id": sd["as_lifecycle"]["current_cycle_id"]}
        order.structured_data = sd
        flag_modified(order, "structured_data")
        db.commit()
        return {"success": True}, 200

    monkeypatch.setattr(push_module, "run_manual_push", register_push)
    monkeypatch.setattr(*patch_target("as_room_send"),
                        lambda kind, data, **_kw: calls["as_room"].append(data) or {"success": True})
    monkeypatch.setattr(*patch_target("undo_notify_done"), lambda db, o, who, **_kw: calls["done"].append(o.id))
    monkeypatch.setattr(*patch_target("undo_notify_partner"), lambda db, o: calls["partner"].append(o.id))
    return calls


def _user(uid: int) -> User:
    return db_session.get(User, uid)


def _state(oid: int) -> dict:
    """취소 뒤 누르기 전과 같아야 하는 값(기록용 칸만 뺀다)."""
    order = _fresh(oid)
    sd = copy.deepcopy(order.structured_data)
    for key in ("history", "stage_updated_at", "updated_at", "stage_updated_by"):
        sd["workflow"].pop(key, None)
    construction = sd.get("construction") or {}
    construction.pop("undo", None)
    if not construction:
        sd.pop("construction", None)
    for key in ("as_lifecycle", "as_log", push_module.PUSH_HISTORY_KEY):
        sd.pop(key, None)
    # 취소한 AS 접수의 대화 줄(지운 표시)과 빈 AS 칸은 지금 있는 [AS 접수 취소]가 남기는 기록이다.
    shipment = sd.get("shipment") or {}
    assert all(r.get("deleted") or "취소됨" in r["text"] for r in shipment.pop("as_log", []) if order.status != "AS_RECEIVED")
    sd["shipment"] = {k: v for k, v in shipment.items() if v}
    if not (sd["schedule"].get("as_visit") or {}).get("date"):
        sd["schedule"].pop("as_visit", None)
    return {"sd": {k: v for k, v in sd.items() if v not in ({}, [], None)}, "stage": read_main_stage(order),
            "shown": [show(order, order.structured_data) for show in (shown_stage, new_shown_stage)],
            "status": order.status, "erp": order.erp_stage_code, "logistics": read_logistics(order),
            "as": read_as_status(order), "date": order.scheduled_date,
            "attempts": [(a.id, a.status, a.is_current, a.evidence, a.completed_at, a.completed_by, a.fail_reason)
                         for a in _attempts(oid)]}


def _view(oid: int, uid: int, day=None):
    return undo_view(_fresh(oid), _user(uid), day or get_today_kst())


def _undo(client, oid: int, undo_id: str):
    return client.post(f"/api/orders/{oid}/construction/undo", json={"undo_id": undo_id})


def _ok(resp):
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


def _full(client, oid):
    return client.post(f"/api/orders/{oid}/construction/complete", json={})


def _visit(client, oid):
    return _complete(client, oid, [UID_A], visit_date=get_today_kst().isoformat())


def _failed(client, oid):
    return client.post(f"/api/orders/{oid}/construction/fail", json={
        "reason": "product_defect", "detail": "가짜 문짝 파손",
        "reschedule_date": (get_today_kst() + timedelta(days=5)).isoformat()})


def _as(client, oid):
    return client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 문짝 처짐", **SCREEN})


def _again(client, oid):
    """화면(foms-as-left.js)처럼 한 만큼 마친 뒤 다시 접수한다."""
    _ok(client.post(f"/api/orders/{oid}/as/installer-done", json={"note": "가짜 문짝 조정"}))
    return _as(client, oid)


def _as_visit_ready(client, uid: int) -> int:
    """시공 완료 · AS 접수까지 된 주문. 뒤 단추는 AS 방문을 끝내고 남은 것을 다시 접수한다."""
    oid = _ready(client, split=False)
    _ok(_full(client, oid))
    _ok(_as(client, oid))
    _assign(oid, _user(uid).name)  # 담당 기사만 AS 를 끝낼 수 있다(사장님 2026-12-23)
    return oid


def _ready(client, *, split: bool = True, started: bool = True) -> int:
    oid = _make_order("CONSTRUCTION", items=None if split else [{"uid": UID_A, "product_name": "화장대"}])
    order = _fresh(oid)
    sync_erp_flat_columns(order, order.structured_data)   # 실제 주문처럼 날짜 칸을 맞춰 둔다
    db_session.commit()
    if started:
        _ok(_start(client, oid))
        _seed_evidence(oid)
    return oid


CASES = {
    "start": (lambda c: _ready(c, started=False), _start),
    "visit": (_ready, _visit),
    "complete": (lambda c: _ready(c, split=False), _full),
    "fail": (lambda c: _ready(c, split=False), _failed),
    "as": (lambda c: _ready(c, split=False), _as),
}


@pytest.mark.parametrize("action", list(CASES))
def test_press_undo_press_again(client, action):
    uid = _login(client)
    make, press = CASES[action]
    oid = make(client)
    before = _state(oid)
    _ok(press(client, oid))
    pressed = _state(oid)
    assert pressed != before

    view = _view(oid, uid)
    assert view and view["action"] == action, view
    body = _ok(_undo(client, oid, view["id"]))
    assert body["success"] and body["data"]["action"] == action
    assert _state(oid) == before

    _ok(press(client, oid))
    assert _state(oid)["stage"] == pressed["stage"] and _state(oid)["as"] == pressed["as"]
    assert _view(oid, uid)["action"] == action
    events = [e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=oid)]
    assert events.count("CONSTRUCTION_UNDONE") == 1


def test_more_as_press_undo_press_again(client):
    """추가AS — 취소하면 다시 접수한 건만 없어지고 앞서 마친 AS 와 그 처리 내용은 그대로다."""
    uid = _login(client)
    oid = _as_visit_ready(client, uid)
    first = _fresh(oid).structured_data["as_lifecycle"]["current_cycle_id"]
    _ok(_again(client, oid))
    view = _view(oid, uid)
    assert view["action"] == "as_again" and view["label"] == "추가AS 취소"
    _ok(_undo(client, oid, view["id"]))
    order = _fresh(oid)
    cycles = order.structured_data["as_lifecycle"]["cycles"]
    assert [c["cycle_id"] for c in cycles] == [first] and cycles[0].get("completed_date")
    assert (read_main_stage(order), order.status) == ("COMPLETED", "AS_COMPLETED")   # 앞 AS 를 마친 그대로
    assert any("가짜 문짝 조정" in r["text"] and not r.get("deleted") for r in order.structured_data["shipment"]["as_log"])
    _ok(_as(client, oid))
    assert _view(oid, uid)["action"] == "as_again"


def test_steps_come_back_one_by_one(client):
    uid = _login(client)
    oid = _ready(client, split=False, started=False)
    first = _state(oid)
    _ok(_start(client, oid))
    _seed_evidence(oid)
    _ok(_full(client, oid))
    for action in ("complete", "start"):
        view = _view(oid, uid)
        assert view["action"] == action
        _ok(_undo(client, oid, view["id"]))
    assert _view(oid, uid) is None
    now = _state(oid)
    assert now["stage"] == first["stage"] and now["attempts"] == []
    # 올린 사진과 서명은 그대로 — 다시 시작해도 지워지지 않는다.
    _ok(_start(client, oid))
    evidence = _fresh(oid).structured_data["construction"]["evidence"]
    assert evidence["after"] == [9001, 9002] and evidence["signature_att_id"] == 9003


def test_next_day_only_office(client):
    uid = _login(client)
    oid = _ready(client, split=False)
    _ok(_full(client, oid))
    view, tomorrow = _view(oid, uid), get_today_kst() + timedelta(days=1)
    other = _login(client)
    assert _view(oid, other) is None
    assert _undo(client, oid, view["id"]).status_code == 403
    assert _view(oid, uid, tomorrow) is None
    office = _login(client, role="ADMIN", team=None)
    assert _view(oid, office, tomorrow)["id"] == view["id"]
    _ok(_undo(client, oid, view["id"]))
    assert read_main_stage(_fresh(oid)) == "CONSTRUCTION"


def test_same_button_twice_undoes_once(client):
    uid = _login(client)
    oid = _ready(client, split=False)
    _ok(_full(client, oid))
    view = _view(oid, uid)
    _ok(_undo(client, oid, view["id"]))
    after = _state(oid)
    again = _undo(client, oid, view["id"])
    assert again.status_code == 409 or again.get_json()["data"] == {"replayed": True}
    assert _state(oid) == after


def test_closed_month_blocks(client):
    uid = _login(client)
    oid = _ready(client, split=False)
    _ok(_full(client, oid))
    view = _view(oid, uid)
    db_session.add(InstallerPayStatement(month=get_today_kst().strftime("%Y-%m"), worker_key="가짜기사", worker_name="가짜기사",
                                         status="CLOSED"))
    db_session.commit()
    before = _state(oid)
    resp = _undo(client, oid, view["id"])
    assert resp.status_code == 409 and resp.get_json()["code"] == "MONTH_CLOSED"
    assert _state(oid) == before


def test_fail_blocked_after_next_team_started(client):
    uid = _login(client)
    oid = _ready(client, split=False)
    _ok(_failed(client, oid))
    view = _view(oid, uid)
    db_session.add(OrderEvent(order_id=oid, event_type="PRODUCTION_STARTED", payload={}))
    db_session.commit()
    resp = _undo(client, oid, view["id"])
    assert resp.status_code == 409 and resp.get_json()["code"] == "RECEIVER_STARTED"


def test_stage_moved_hides_button_and_blocks(client):
    uid = _login(client)
    oid = _ready(client, split=False)
    _ok(_full(client, oid))
    view = _view(oid, uid)
    _ok(_as(client, oid))   # 완료 뒤 AS 접수 → AS 부터 취소
    assert _view(oid, uid)["action"] == "as"
    assert _undo(client, oid, view["id"]).status_code == 409
    _ok(_undo(client, oid, _view(oid, uid)["id"]))
    assert _view(oid, uid)["action"] == "complete"


def test_cancel_is_told_only_where_first_told(client, told):
    uid = _login(client)
    oid = _ready(client, split=False)
    _ok(_full(client, oid))
    _ok(_undo(client, oid, _view(oid, uid)["id"]))
    assert told == {"as_room": [], "done": [oid], "partner": [oid]}

    _ok(_as(client, oid))   # AS 접수로 닫힌 완료는 완료 알림이 안 나갔다 — AS방만
    _ok(_undo(client, oid, _view(oid, uid)["id"]))
    assert told["done"] == [oid] and len(told["as_room"]) == 1
    assert told["as_room"][0]["text"].startswith("[AS 접수 취소]")
    assert db_session.query(SecurityLog).filter(SecurityLog.message.contains("취소")).count() >= 1


def test_office_as_not_told_to_room(client, told):
    uid = _login(client, role="ADMIN", team=None)
    oid = _ready(client, split=False)
    _ok(_as(client, oid))
    _ok(_undo(client, oid, _view(oid, uid)["id"]))
    assert told["as_room"] == []


def test_partner_history_drops_undone_completion(client):
    uid = _login(client)
    oid = _ready(client, split=False)

    def lines():
        rows = db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id).all()
        return [r for r in _event_lines(rows) if r and "시공 끝" in str(r)]

    _ok(_full(client, oid))
    assert len(lines()) == 1
    _ok(_undo(client, oid, _view(oid, uid)["id"]))
    assert lines() == []
    _ok(_full(client, oid))
    assert len(lines()) == 1
