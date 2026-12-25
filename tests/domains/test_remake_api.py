"""재시공(장 하나만 다시 만들기) API 계약 — 설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §4 · §5.

고정하는 것: 스위치 꺼짐 404 · 상태 전이(접수 → 판단 → 제작 시작 → 제작 완료) · 순서 틀림 409 · 빈 입력 400 ·
같은 열쇠 다시 보내기(쓰기 없음) · 회차 번호 · 권한 403 · [시공 완료] 문지기(REMAKE_OPEN) · 다른 단추 409(REMAKE_ACTIVE) ·
재방문은 공장 단계와 상관없이 잡힘 · 밤 자동 완료가 열린 주문을 건너뜀. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import datetime
import itertools
import json
import re
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import generate_password_hash

import foms.api.remake as old_api
from db import db_session
from foms.areas.remake.queries import remake_rows as new_photos
from foms.areas.remake.routes import remake as new_api
from foms.areas.remake.routes.remake import NEW_VIEWS
from foms.areas.remake.schemas import remake_notice as new_names
from foms.areas.remake.schemas.remake_rows import VIEW_PREFIX
from foms.areas.remake.service import remake_board as new_board
from foms.areas.remake.service import remake_notice as new_notice
from foms.areas.remake.service import remake_service as new_svc
from foms.areas.remake.service import remake_state as new_rs
from foms.services.notifications import remake_notice as old_notice
from foms.services.orders import remake_service as old_svc
from foms.services.orders import remake_state as rs
from foms.services.production import remake_rows as old_rows
from foms.services.shipment import remake_board as old_board
from models import Notification, Order, OrderAttachment, OrderConstructionAttempt, OrderEvent, User
from tests.support.remake_paths import patch_target

_seq = itertools.count(1)


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _login(client, *, role: str = "ADMIN", team: str | None = "CS") -> User:
    n = next(_seq)
    user = User(username=f"remake-{n}", password=generate_password_hash("pw"), role=role, team=team,
                name=f"가짜사람{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _order(*, stage: str = "CONSTRUCTION", order_id: int | None = None) -> int:
    sd = {"workflow": {"stage": stage}, "shipment": {"construction_workers": ["가짜기사"]},
          "parties": {"customer": {"name": "가짜고객"}},
          "items": [{"product_name": "가짜 붙박이장", "spec_width": "1200", "quantity": 2},
                    {"product_name": "가짜 신발장", "quantity": 1}]}
    order = Order(id=order_id, received_date="2026-11-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status=stage, manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code=stage, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _reload(order_id: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _post(client, oid: int, path: str = "", body: dict | None = None, key: str | None = None):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post(f"/api/orders/{oid}/remake{path}", json=body or {}, headers=headers)


def _register(client, oid: int, **extra):
    return _post(client, oid, "", {"item_refs": ["idx:0"], "reason": "make", "note": "가짜 흠집", **extra})


def _status(oid: int) -> str | None:
    return _reload(oid).remake_status


# ── 스위치 ───────────────────────────────────────────────
def test_switch_off_is_404_and_nothing_written(client, monkeypatch) -> None:
    monkeypatch.setenv(rs.FLAG, "false")
    _login(client)
    oid = _order()
    assert client.get(f"/api/orders/{oid}/remake/form").status_code == 404
    assert _register(client, oid).status_code == 404
    assert client.post("/api/installer-pay/remake-line", json={"order_id": oid}).status_code == 404
    assert "remake" not in (_reload(oid).structured_data or {}) and _status(oid) is None


# ── 전이 ─────────────────────────────────────────────────
def test_full_flow_factory_route(client) -> None:
    _login(client)
    oid = _order()
    form = client.get(f"/api/orders/{oid}/remake/form").get_json()
    assert form["success"] is True and form["data"]["next_no"] == 1 and form["data"]["remake"] is None
    assert [i["ref"] for i in form["data"]["items"]] == ["idx:0", "idx:1"]

    resp = _register(client, oid)
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    view = body["data"]["remake"]
    assert (view["no"], view["status"], view["open"]) == (1, rs.RECEIVED, True)
    assert [i["name"] for i in view["items"]] == ["가짜 붙박이장"]
    assert _status(oid) == rs.RECEIVED

    assert _post(client, oid, "/decide", {"route": "factory"}).get_json()["data"]["remake"]["status"] == rs.TO_FACTORY
    assert _post(client, oid, "/make", {"step": "start"}).get_json()["data"]["remake"]["status"] == rs.MAKING
    assert _post(client, oid, "/make", {"step": "done"}).get_json()["data"]["remake"]["status"] == rs.MADE
    assert _status(oid) == rs.MADE
    kinds = {e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=oid)}
    assert {"REMAKE_REGISTERED", "REMAKE_DECIDED", "REMAKE_MAKING", "REMAKE_MADE"} <= kinds


def test_fix_route_goes_to_drawing_fix(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    resp = _post(client, oid, "/decide", {"route": "fix"})
    assert resp.status_code == 200 and _status(oid) == rs.DRAWING_FIX


def test_visit_can_be_set_right_after_register(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    resp = _post(client, oid, "/visit", {"date": "2026-12-20", "time": "10:00", "workers": ["가짜재방문"]})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    view = resp.get_json()["data"]["remake"]
    assert view["visit"]["date"] == "2026-12-20" and view["revisit_ready"] is True
    sd = _reload(oid).structured_data
    assert sd["shipment"]["construction_workers"] == ["가짜재방문"]
    assert sd["shipment"].get("main_installers") == ["가짜기사"]


def test_visit_save_pushes_only_newly_added_installer(client, monkeypatch) -> None:
    """재방문 [저장] — 새로 들어간 기사님에게만 배정 푸시(12-17 '재방문도 푸시'), 같은 키 다시 보내기는 안 보낸다."""
    calls = []
    monkeypatch.setattr(*patch_target("notify_installer_assigned"), lambda db, order, names, **kw: calls.append(list(names)))
    _login(client)
    oid = _order()
    _register(client, oid)
    assert _post(client, oid, "/visit", {"date": "2026-12-20", "workers": ["가짜재방문"]}).status_code == 200
    assert _post(client, oid, "/visit", {"date": "2026-12-21", "workers": ["가짜재방문", "가짜둘째"]},
                 key="k-visit-2").status_code == 200
    assert _post(client, oid, "/visit", {"date": "2026-12-21", "workers": ["가짜재방문", "가짜둘째"]},
                 key="k-visit-2").get_json()["data"]["replayed"] is True
    assert calls == [["가짜재방문"], ["가짜둘째"]]


# ── 409 · 400 ────────────────────────────────────────────
def test_order_mistakes_are_409(client) -> None:
    _login(client)
    oid = _order()
    assert _post(client, oid, "/decide", {"route": "factory"}).status_code == 409   # 열린 건 없음
    _register(client, oid)
    again = _register(client, oid)
    assert again.status_code == 409 and again.get_json()["code"] == "REMAKE_ALREADY_OPEN"
    start = _post(client, oid, "/make", {"step": "start"})
    assert start.status_code == 409 and start.get_json()["code"] == "REMAKE_ORDER"
    _post(client, oid, "/decide", {"route": "factory"})
    assert _post(client, oid, "/decide", {"route": "fix"}).status_code == 409
    assert _post(client, oid, "/make", {"step": "done"}).status_code == 409


def test_not_construction_stage_is_409(client) -> None:
    _login(client)
    oid = _order(stage="PRODUCTION")
    resp = _register(client, oid)
    assert resp.status_code == 409 and resp.get_json()["code"] == "REMAKE_STAGE"


def test_empty_inputs_are_400(client) -> None:
    _login(client)
    oid = _order()
    assert _post(client, oid, "", {"item_refs": [], "reason": "make"}).status_code == 400
    assert _post(client, oid, "", {"item_refs": ["idx:0"], "reason": ""}).status_code == 400
    assert _post(client, oid, "", {"item_refs": ["nope"], "reason": "make"}).status_code == 400
    assert _register(client, oid, photo_ids=[99999999]).status_code == 400
    _register(client, oid)
    assert _post(client, oid, "/decide", {"route": "x"}).status_code == 400
    assert _post(client, oid, "/make", {"step": "x"}).status_code == 400
    assert _post(client, oid, "/visit", {"date": "", "workers": ["가짜"]}).status_code == 400
    assert _post(client, oid, "/visit", {"date": "2026-12-20", "workers": []}).status_code == 400
    assert client.post("/api/installer-pay/remake-line", json={}).status_code == 400
    bad = client.post("/api/installer-pay/remake-line", json={"order_id": oid, "cycle_id": "c", "amount": -1})
    assert bad.status_code == 400


def test_unknown_order_is_404(client) -> None:
    _login(client)
    assert _register(client, 99999999).status_code == 404


# ── 멱등 · 회차 ──────────────────────────────────────────
def test_same_key_replays_without_second_write(client) -> None:
    _login(client)
    oid = _order()
    first = _register(client, oid, idempotency_key="k-remake-1")
    assert first.status_code == 200 and first.get_json()["data"]["replayed"] is False
    version = _reload(oid).mutation_version
    second = _register(client, oid, idempotency_key="k-remake-1")
    assert second.status_code == 200 and second.get_json()["data"]["replayed"] is True
    assert _reload(oid).mutation_version == version
    assert len(_reload(oid).structured_data["remake"]["cycles"]) == 1


def test_cycle_number_counts_up(client) -> None:
    from foms.services.orders.remake_service import close_on_complete
    _login(client)
    oid = _order()
    _register(client, oid)
    order = _reload(oid)
    close_on_complete(order, actor_user_id=None)
    db_session.commit()
    assert _status(oid) is None
    resp = _register(client, oid)
    assert resp.status_code == 200 and resp.get_json()["data"]["remake"]["no"] == 2


# ── 권한 ─────────────────────────────────────────────────
def test_permissions(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    _login(client, role="STAFF", team="SALES")
    assert _post(client, oid, "/make", {"step": "start"}).status_code == 403
    assert client.post("/api/installer-pay/remake-line",
                       json={"order_id": oid, "cycle_id": "x", "amount": 1}).status_code == 403
    _login(client, role="STAFF", team="PRODUCTION")
    assert _register(client, oid).status_code == 403
    with client.session_transaction() as sess:
        sess.clear()
    assert _register(client, oid).status_code in (401, 302)


# ── 문지기 · 다른 단추 ────────────────────────────────────
def test_construction_complete_is_blocked_while_open(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
    assert resp.status_code == 409
    assert rs.REMAKE_GATE_CODE in resp.get_data(as_text=True)


def test_construction_complete_waits_for_revisit_day(client, monkeypatch) -> None:
    """재방문 날짜 · 기사님을 잡아도 그 날 전에는 완료로 닫지 못한다(2026-12-16 사장님 답)."""
    import datetime as _dt
    import foms.api.construction.orders as co
    _login(client)
    oid = _order()
    _register(client, oid)
    assert _post(client, oid, "/visit", {"date": "2026-12-20", "workers": ["가짜재방문"]}).status_code == 200
    monkeypatch.setattr(co, "get_today_kst", lambda: _dt.date(2026, 12, 19))
    resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
    body = resp.get_data(as_text=True)
    assert resp.status_code == 409 and rs.REMAKE_GATE_CODE in body and "12/20" in body
    assert rs.revisit_early_message(rs.open_cycle(_reload(oid).structured_data), "2026-12-20") is None


def test_other_buttons_are_409_while_open(client) -> None:
    _login(client)
    oid = _order()
    _register(client, oid)
    fail = client.post(f"/api/orders/{oid}/construction/fail", json={"reason": "가짜 사유"})
    assert fail.status_code == 409 and rs.REMAKE_ACTIVE_CODE in fail.get_data(as_text=True)
    assert rs.remake_block_body(_reload(oid), "rework") is not None


# ── 밤 자동 완료 ──────────────────────────────────────────
def test_nightly_auto_complete_skips_open_remake() -> None:
    import importlib.util
    import sys
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / "tools" / "ops" / "bulk_complete_past_construction.py"
    spec = importlib.util.spec_from_file_location("bulk_complete_past_construction_remake", path)
    tool = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(tool)
    core = sys.modules["bulk_complete_past_construction_core"]
    classify_row, REMAKE_OPEN_REASON = core.classify_row, core.REMAKE_OPEN_REASON
    row = {"is_erp_order": True, "status": "CONSTRUCTION", "erp_stage_code": "CONSTRUCTION",
           "erp_construction_date": "2026-12-01", "remake_status": rs.RECEIVED}
    assert classify_row(row)[:2] == (None, REMAKE_OPEN_REASON)
    row["remake_status"] = None
    assert classify_row(row)[1] != REMAKE_OPEN_REASON


# ── 알림: 접수는 도면팀도 ERP 알림으로 받는다(사장님 12-21 "요청 알림에 재시공건도") ──────────
def test_register_notice_reaches_drawing_team_but_not_construction(client) -> None:
    from models import Notification, NotificationUserState

    drawer = User(username="remake-drawer", password=generate_password_hash("pw"), role="STAFF", team="DRAWING",
                  name="가짜도면", is_active=True)
    installer = User(username="remake-installer", password=generate_password_hash("pw"), role="STAFF",
                     team="CONSTRUCTION", name="가짜시공", is_active=True)
    db_session.add_all([drawer, installer])
    db_session.commit()
    drawer_id, installer_id = drawer.id, installer.id
    _login(client)
    oid = _order()
    assert _register(client, oid).status_code == 200

    def _got(uid: int, kind: str) -> bool:
        return (db_session.query(NotificationUserState).join(Notification, Notification.id == NotificationUserState.notification_id)
                .filter(NotificationUserState.user_id == uid, Notification.order_id == oid,
                        Notification.notification_type == kind).count() > 0)

    assert _got(drawer_id, "REMAKE_REGISTERED")
    assert not _got(installer_id, "REMAKE_REGISTERED")  # 대조군 — 시공팀은 여전히 안 받는다
    _post(client, oid, "/decide", {"route": "factory"})
    _post(client, oid, "/make", {"step": "start"})
    _post(client, oid, "/make", {"step": "done"})
    assert not _got(drawer_id, "REMAKE_MADE")  # 도면팀은 접수만 받는다


# ── 옛 코드와 새 코드(foms/areas/remake)가 같은 요청에 같은 답을 하고 같은 것을 남기는지 ──
_MASKS = (
    (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\b[0-9a-f]{32}\b"), "번호"),
    (re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:[\d:.]+(\+\d\d:\d\d)?"), "때"),
)
_REG = ("", {"item_refs": ["idx:0"], "reason": "make", "note": "가짜 흠집"}, "k-reg")
_VISIT = {"date": "2026-12-20", "time": "10:00", "workers": ["가짜재방문"]}
_WRONG = [("/decide", {"route": "factory"}), ("/cancel", {}), ("", {}), ("", {"item_refs": ["idx:0"]}),
          ("", {"item_refs": "글자", "reason": "make"}), ("", {"item_refs": ["idx:9"], "reason": "make"}),
          ("", {"item_refs": ["idx:0"], "reason": "없는 까닭"}), ("/photos", {"photo_ids": ["사진"]}),
          ("/photos", {"photo_ids": [99999999]}), ("", {**_REG[1], "photo_ids": [99999999]}), ("/visit", _VISIT), ("pay", {})]
_FLOWS = {
    "공장으로": [*_WRONG, ("/photos", {"photo_ids": "내 사진"}), ("", {**_REG[1], "photo_ids": "내 사진"}, "k-reg"),
             ("", {**_REG[1], "photo_ids": "내 사진"}, "k-reg"), ("", _REG[1], "k-reg"), ("", _REG[1]),
             ("/make", {"step": "start"}), ("/visit", {}), ("/visit", _VISIT, "k-v"), ("/visit", _VISIT, "k-v"),
             ("/visit", {**_VISIT, "date": "글자"}), ("/visit", {**_VISIT, "workers": ["가짜재방문", "가짜둘째"]}),
             ("/decide", {"route": "없음"}), ("/decide", {"route": "factory", "decided_reason": "make"}), ("/cancel", {}),
             ("/make", {"step": "없음"}), ("/make", {"step": "done"}), ("/make", {"step": "start"}), ("/make", {"step": "done"}),
             ("pay", {"amount": "글자"}), ("pay", {"amount": -1}), ("pay", {"amount": 30000}), ("pay", {"amount": 0})],
    "도면 고치기": [_REG, ("/decide", {"route": "fix", "decided_reason": "없는 까닭"}), ("/decide", {"route": "fix"}), ("/cancel", {}),
               ("/make", {"step": "start"})],
    "취소하고 다시": [("", {**_REG[1], "rest_installed": False}), ("/cancel", {"note": " 가짜 까닭 "}, "k-c"),
                ("/cancel", {"note": " 가짜 까닭 "}, "k-c"), ("/cancel", {}), _REG, ("/cancel", {})],
}


def _kept(oid: int) -> list:
    """요청 하나가 끝난 뒤 주문 문서 · 재시공 칸 · 방문 줄에 남은 것."""
    order = _reload(oid)
    visits = db_session.query(OrderConstructionAttempt).filter_by(order_id=oid).order_by(OrderConstructionAttempt.id)
    skip = {"id", "order_id", "created_at", "updated_at"}
    return [order.status, order.erp_stage_code, order.remake_status, order.structured_data,
            [{c.name: getattr(v, c.name) for c in v.__table__.columns if c.name not in skip} for v in visits]]


def _play(client, steps: list[tuple]) -> list:
    """요청을 차례로 보내고 답과 남은 것을 모은다. 시각과 새로 매긴 번호는 가린다."""
    oid, photo_id, seen = _order(order_id=71000000 + next(_seq)), 72000000 + next(_seq), []
    photo = OrderAttachment(id=photo_id, order_id=oid, filename="가짜.jpg", file_type="image", category="construction",
                            file_size=1, storage_key=f"가짜/{oid}.jpg")
    db_session.add(photo)
    db_session.commit()
    for path, sent, *key in steps:
        body = {k: [photo_id] if v == "내 사진" else v for k, v in sent.items()}
        if path == "pay":
            cycles = json.dumps(_reload(oid).structured_data)
            found = re.search(r'"cycle_id": "([^"]+)"', cycles)
            body = {"order_id": oid, "cycle_id": found[1] if found else "", **body} if sent else body
            answer = client.post("/api/installer-pay/remake-line", json=body)
        else:
            answer = _post(client, oid, path, body, *(f"{k}-{oid}" for k in key))
        form = client.get(f"/api/orders/{oid}/remake/form")
        seen.append([path, answer.status_code, answer.get_json(), form.status_code, form.get_json(), _kept(oid)])
    events = db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id)
    seen.append([[e.event_type, e.payload] for e in events])
    notices = db_session.query(Notification).filter_by(order_id=oid).order_by(Notification.id)
    seen.append([[n.notification_type, n.title, n.message, n.target_team] for n in notices])
    text = json.dumps(seen, ensure_ascii=False, sort_keys=True, default=str)
    for pattern, word in _MASKS:
        text = pattern.sub(word, text)
    text = text.replace(str(oid), "71").replace(str(photo_id), "72")
    return json.loads(re.sub(r'"(\w*(event|attempt|receipt)_id)": \d+', r'"\1": 0', text))


@pytest.mark.parametrize("role,team", [("ADMIN", "CS"), ("STAFF", "CONSTRUCTION"), ("STAFF", "DRAWING"),
                                       ("STAFF", "PRODUCTION"), ("STAFF", "SHIPMENT"), (None, None)])
@pytest.mark.parametrize("flow", _FLOWS)
def test_new_code_answers_and_stores_the_same(client, monkeypatch, role, team, flow) -> None:
    if role:
        _login(client, role=role, team=team)
    results = []
    for views in ({name: getattr(old_api, name.split(".")[1]) for name in NEW_VIEWS}, NEW_VIEWS):
        for name, view in views.items():
            monkeypatch.setitem(client.application.view_functions, name, view)
        results.append(_play(client, _FLOWS[flow]))
    assert results[0] == results[1]
    if role == "ADMIN":
        assert 500 not in (codes := {step[1] for step in results[0][:-2]}) and 200 in codes


def _masked(value) -> list:
    """시각과 새로 매긴 번호를 가린 값."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    for pattern, word in _MASKS:
        text = pattern.sub(word, text)
    return json.loads(text)


def _both_views(client, monkeypatch, ask) -> list:
    """옛 view 와 새 view 를 번갈아 끼우고 같은 물음의 답(코드 · 본문 · 저장 금지 머리글)을 모은다."""
    seen = []
    for views in ({name: getattr(old_api, name.split(".")[1]) for name in NEW_VIEWS}, NEW_VIEWS):
        for name, view in views.items():
            monkeypatch.setitem(client.application.view_functions, name, view)
        seen.append([(a.status_code, a.get_json(), a.headers.get("Cache-Control")) for a in ask()])
    return seen


def test_new_names_hold_the_same_values() -> None:
    assert (new_names.SHIPMENT_TEAM, new_names.DRAWING_TEAM, new_names.ADMIN_ROLE) == (
        old_notice._SHIPMENT_TEAM, old_notice._DRAWING_TEAM, old_notice._ADMIN_ROLE)
    assert new_rs.REASONS == rs.REASONS and VIEW_PREFIX == old_rows._VIEW_PREFIX
    assert new_board.KIND == old_board.KIND
    assert new_rs.REASON_WORDS == old_board._REASON_WORDS
    assert {s: new_rs.STATUS_WORDS.get(s) for s in rs.OPEN_STATUSES} == old_board._STATUS_WORDS
    # 옛 상태 목록은 옮기지 않았다. 새 코드의 열린 상태 목록이 그 값을 모두 담는다.
    assert set(new_rs.OPEN_STATUSES) == set(rs.STATUSES)


# ── 저장하는 함수에 같은 값을 넣어 견준다(방문 줄이 있는 주문) ──
_NOW = datetime.datetime(2026, 12, 20, 1, 2, 3)
_REGISTER = ("register_remake", {"item_refs": ["idx:0"], "reason": "make", "note": "가짜 흠집"})
_DECIDE = ("decide_remake", {"route": "factory", "decided_reason": "drawing"})
_CALLS = {
    "나머지는 달았다": [_REGISTER, _DECIDE, ("make_remake", {"step": "start"}),
                 ("set_remake_visit", {"date": "2026-12-21", "time": "오전", "workers": ["가짜둘째"]}),
                 ("make_remake", {"step": "done"}), ("set_remake_pay", {"amount": 30000}), ("close_on_complete", {})],
    "하나도 못 달았다": [("register_remake", {**_REGISTER[1], "rest_installed": False}), ("cancel_remake", {"note": "가짜 까닭"})],
    "정한 뒤 취소": [_REGISTER, _DECIDE, ("cancel_remake", {})],
    "억지로 완료": [_REGISTER, ("close_on_forced_complete", {}), ("close_on_forced_complete", {})],
    "주문 취소": [_REGISTER, ("close_on_order_cancel", {}), ("close_on_order_cancel", {})],
}


def _call(svc, oid: int, name: str, values: dict, actor: int):
    order = _reload(oid)
    if name.startswith("close_on"):
        return getattr(svc, name)(order, actor_user_id=actor, now=_NOW)
    if name != "make_remake":
        values = {"actor_name": "가짜사람", **values} if name in ("register_remake", "set_remake_visit", "set_remake_pay") else values
    if name == "set_remake_pay":
        values = {**values, "cycle_id": order.structured_data["remake"]["current_cycle_id"]}
    result = getattr(svc, name)(db_session, order_id=oid, actor_user_id=actor, scope_hash=f"{oid}-{name}-{values}"[:64],
                                request_hash="같은 요청", now=_NOW, **values)
    return result.replayed


@pytest.mark.parametrize("calls", _CALLS)
def test_new_service_stores_the_same(client, calls) -> None:
    actor, results = _login(client).id, []
    for svc in (old_svc, new_svc):
        oid, seen = _order(), []
        order = _reload(oid)
        order.structured_data = {**order.structured_data, "construction": {"evidence": {
            "after": [{"attachment_id": 1}], "signature": {"attachment_id": 3}}}}
        db_session.add(OrderConstructionAttempt(order_id=oid, status="IN_PROGRESS", is_current=True, evidence={}))
        db_session.commit()
        for name, values in _CALLS[calls]:
            told = _call(svc, oid, name, values, actor)
            db_session.commit()
            seen.append([name, told, _kept(oid)])
        events = db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id)
        seen.append([[e.event_type, e.payload, e.created_at] for e in events])
        results.append(_masked(seen))
    assert results[0] == results[1]
    assert results[0][0][2][4][0]["status"] == ("REWORKED" if calls == "하나도 못 달았다" else "VISITED")


@pytest.mark.parametrize("as_text", [False, True])
def test_new_hooks_read_the_document_the_same(as_text) -> None:
    """상태 칸 맞추기와 건 닫기. 문서가 사전이 아니라 글자로 담긴 주문에도 옛 코드와 똑같이 한다."""
    results = []
    for svc in (old_svc, new_svc):
        doc = {"remake": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "status": rs.MAKING}]}}
        order = Order(structured_data=json.dumps(doc) if as_text else doc, remake_status="틀린 값")
        svc.reproject(order)
        first = order.remake_status
        closed = svc.close_on_complete(order, actor_user_id=7, now=_NOW)
        results.append([first, closed, order.remake_status, order.structured_data])
    assert results[0] == results[1]
    assert results[0][:3] == ([None, False, None] if as_text else [rs.MAKING, True, None])


@pytest.mark.parametrize("name,values", [_REGISTER, _DECIDE, ("cancel_remake", {})])
def test_new_service_leaves_a_text_document_alone(client, name, values) -> None:
    """문서가 글자로 담긴 주문은 옛 코드가 고치지 못한다. 새 코드도 같은 오류를 내고 문서를 그대로 둔다."""
    actor, results = _login(client).id, []
    text = json.dumps({"remake": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "status": rs.RECEIVED}]}})
    for svc in (old_svc, new_svc):
        oid = _order()
        _reload(oid).structured_data = text
        db_session.commit()
        with pytest.raises(Exception) as caught:
            _call(svc, oid, name, values, actor)
        db_session.rollback()
        results.append([caught.typename, str(caught.value), _kept(oid)])
    assert results[0] == results[1] and results[0][2][3] == text


# ── 알림 ──
@pytest.mark.parametrize("kind", [old_notice.TYPE_REGISTERED, old_notice.TYPE_TO_FACTORY, old_notice.TYPE_MADE])
def test_new_notice_tells_the_same_people(client, monkeypatch, kind) -> None:
    lead = _login(client, role="STAFF", team="PRODUCTION")
    lead.production_lead = True
    not_lead = _login(client, role="STAFF", team="SHIPMENT")
    not_lead.production_lead = True  # 생산팀이 아니면 반장으로 치지 않는다.
    db_session.commit()
    _login(client)
    lead_id, results = lead.id, []
    for notice in (old_notice, new_notice):
        oid, sent = _order(), []
        monkeypatch.setattr(notice, "enqueue_push_for_notification", lambda _id, db: sent.append("푸시"))
        monkeypatch.setattr(notice, "emit_erp_notification_to_users", lambda users, body: sent.append(
            [sorted(users), {k: v for k, v in body.items() if k not in ("notification_id", "order_id")}]))
        monkeypatch.setattr(notice, "send_drawing_room_message", lambda db, order, text: sent.append(text))
        made = notice.notify(db_session, _reload(oid), kind, no=2, items=["가짜장"], actor_user_id=None)
        rows = db_session.query(Notification).filter_by(order_id=oid).order_by(Notification.id)
        results.append([made, sent, [[n.notification_type, n.title, n.message, n.target_type, n.target_team, n.target_role,
                                      n.target_user_id, n.is_read] for n in rows]])
    assert results[0] == results[1]
    assert results[0][0] > 0 and "푸시" in results[0][1]
    if kind == old_notice.TYPE_TO_FACTORY:
        assert [row[6] for row in results[0][2]] == [lead_id]


# ── 답 꼴과 거절 ──
def test_new_views_refuse_the_same(client, monkeypatch) -> None:
    oid, gone = _order(), _order()
    _reload(gone).status = "DELETED"
    db_session.commit()

    def ask() -> list:
        answers = []
        for target in (oid, gone, 2000000000):
            answers.append(client.get(f"/api/orders/{target}/remake/form"))
            answers += [_post(client, target, path, body) for path, body in (
                ("/photos", {"photo_ids": [1]}), ("", {**_REG[1], "photo_ids": [1]}), ("", {**_REG[1], "photo_ids": {"0": 1}} if target != oid else {}),
                ("/cancel", {}), ("/decide", {"route": "factory"}), ("/make", {"step": "start"}), ("/visit", _VISIT))]
            answers += [client.post("/api/installer-pay/remake-line", json=body)
                        for body in ({}, {"order_id": "글자"}, {"order_id": target, "amount": 1})]
        return answers

    codes = set()
    for person in (None, ("STAFF", "SALES"), ("STAFF", "CONSTRUCTION"), ("ADMIN", "CS")):
        if person:
            _login(client, role=person[0], team=person[1])
        old, new = _both_views(client, monkeypatch, ask)
        assert old == new
        codes |= {code for code, _body, _cache in old}
    assert {200, 400, 403, 404, 409} <= codes


def test_new_views_answer_the_same_when_saving_fails(client, monkeypatch) -> None:
    _login(client)
    oid = _order()

    def broken(*_args, **_kwargs):
        raise SQLAlchemyError("가짜 고장")

    monkeypatch.setattr(old_api.svc, "register_remake", broken)
    monkeypatch.setattr(new_api.svc, "register_remake", broken)
    old, new = _both_views(client, monkeypatch, lambda: [_register(client, oid)])
    for (_code, body, _cache), in (old, new):
        body["error"].pop("request_id")  # 요청마다 새로 매기는 번호.
    assert old == new and old[0][0] == 500
    assert _status(oid) is None


# ── 화면에 싣는 자료 ──
def test_new_photos_are_the_same() -> None:
    oid, ids = _order(), []
    for key in (f"가짜/{oid}.jpg", " ", f" 가짜/{oid}-2.png "):
        photo = OrderAttachment(order_id=oid, filename="가짜.jpg", file_type="image", category="construction",
                                file_size=1, storage_key=key)
        db_session.add(photo)
        db_session.commit()
        ids.append(photo.id)
    for asked in ([], ids, [ids[0], ids[0], 2000000000]):
        assert new_photos.read_photos(db_session, asked) == old_rows._photos(db_session, asked)
    assert sorted(old_rows._photos(db_session, ids)) == [ids[0], ids[2]]


@pytest.mark.parametrize("visit", [{}, {"date": "2026-12-20"}, {"date": "2026-12-20", "time": " 오전 "}, {"date": "글자", "time": "10:00"},
                                   {"date": None, "time": "오후"}, {"date": "2026-12-21", "time": "오후 2시", "workers": ["가짜둘째", " "]}])
def test_new_board_row_is_the_same(visit) -> None:
    assert new_board._when(visit) == old_board._when(visit)
    for status in (*rs.OPEN_STATUSES, rs.CLOSED, "없는 상태"):
        for reason in (*rs.REASONS, "없는 까닭", None):
            cycle = {"cycle_id": "c1", "no": 2, "status": status, "reason": "make", "decided_reason": reason, "visit": visit,
                     "items": [{"name": "가짜장"}, {"name": ""}, "글자"], "first_installers": {"workers": ["가짜기사"]}, "note": " 메모 "}
            order = SimpleNamespace(id=7, customer_name="가짜고객",
                                    structured_data={"remake": {"current_cycle_id": "c1", "cycles": [cycle]}})
            old = old_board._row(order, ["가짜셋째", "가짜기사"])
            assert new_board._row(order, ["가짜셋째", "가짜기사"]) == old
            assert (old is None) == (status not in rs.OPEN_STATUSES)


def test_new_board_and_day_table_are_the_same(client) -> None:
    _login(client)
    for day in ("2026-12-21", "2026-12-20", None):
        oid = _order()
        _register(client, oid)
        if day:
            assert _post(client, oid, "/visit", {**_VISIT, "date": day}).status_code == 200
    old = old_board.build_remake_board(db_session, ["가짜셋째", ""])
    assert old is not None and len(old["rows"]) >= 3 and old["undecided"] >= 1
    assert new_board.build_remake_board(db_session, ["가짜셋째", ""]) == old
    dated = SimpleNamespace(schedule_dates=[SimpleNamespace(kind=old_board.KIND, date="2026-12-20"),
                                            SimpleNamespace(kind="construction", date="2026-12-21")])
    assert new_board.remake_visit_dates(dated) == old_board.remake_visit_dates(dated) == {"2026-12-20"}
