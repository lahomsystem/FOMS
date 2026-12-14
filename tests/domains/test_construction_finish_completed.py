"""시공 끝 = 최종 완료(2026-12-14 사장님 "workflow >cs 확인은 빼자 / 시공팀이 완료 하면 완료, as접수 하면 as접수 단계로").

질문 창 답:
* AS 접수 때 = "시공 끝 + AS 접수" — 시공은 끝난 것으로 치고 AS 를 하나 연다.
* 남은 CS 주문 = "한꺼번에 완료로" — AS 열린 주문만 남겨 뒀다가 AS 가 끝나면 넘긴다.
* 보류 중이거나 AS 가 열려 있는 주문은 완료로 넘어가지 않는다.

이름 · 주소 · 전화는 모두 지어낸 값이다. 채널톡 보내기는 가짜(run_manual_push)로 바꾼다.
"""
from __future__ import annotations

import copy
import itertools

import pytest
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

import foms.api.cs.as_construction_push as push_module
from db import db_session
from foms.services.erp_permissions import build_mine_sql_filter, is_order_related_to_user, mine_membership_clause
from foms.services.orders.state_axes import read_as_status, read_hold, read_main_stage
from models import Order, OrderConstructionAttempt, OrderEvent, SecurityLog, User
from tools.ops import close_cs_stage_orders as close_script

_seq = itertools.count(1)

HOLD_MESSAGE = "보류 중인 주문은 완료할 수 없습니다. 보류를 먼저 풀어 주세요."
AS_OPEN_MESSAGE = "AS가 아직 열려 있습니다. AS를 끝내면 완료됩니다."


@pytest.fixture(autouse=True)
def fake_push(monkeypatch):
    """시공팀 AS 접수가 부르는 채널톡 보내기를 가짜로 바꾼다(실제 발송 금지)."""
    calls: list[int] = []

    def fake(db, payload, actor, **_kw):
        calls.append(payload["order_id"])
        return {"success": True}, 200

    monkeypatch.setattr(push_module, "run_manual_push", fake)
    return calls


def _user(*, role: str = "STAFF", team: str = "CONSTRUCTION") -> User:
    n = next(_seq)
    user = User(username=f"finish-{n}", password=generate_password_hash("pw"), role=role, team=team,
                name=f"가짜기사{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, user: User) -> User:
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _order(stage: str, *, held: bool = False, as_open: bool = False, evidence: bool = True,
           workers: list[str] | None = None) -> int:
    workflow: dict = {"stage": stage}
    if held:
        workflow["hold"] = {"active": True, "reason": "가짜 보류"}
    sd: dict = {"workflow": workflow, "parties": {"customer": {"name": "가짜고객"}},
                "shipment": {"construction_workers": list(workers or ["가짜기사"])}}
    if evidence:
        sd["construction"] = {"evidence": {"before": [], "after": [9001, 9002], "signature_att_id": 9003}}
    if as_open:
        sd["as_lifecycle"] = {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": []}]}
    order = Order(received_date="2026-12-01", customer_name="가짜고객", phone="010-0000-0000",
                  address="가짜시 가짜로 1", product="가짜장", status=stage, manager_name="가짜영업",
                  is_erp_order=True, erp_stage_code=stage, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _reload(order_id: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _events(order_id: int) -> list[str]:
    return [e.event_type for e in db_session.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id)]


def _attempt(order_id: int, status: str = "IN_PROGRESS") -> None:
    import uuid

    db_session.add(OrderConstructionAttempt(id=str(uuid.uuid4()), order_id=order_id, status=status,
                                            is_current=True, evidence={}))
    db_session.commit()


# ── 1. 시공 완료 → 바로 완료 ───────────────────────────────────────────────────

def test_construction_complete_skips_cs_even_when_cs_quest_is_not_approved(client) -> None:
    """CS 퀘스트 승인이 비어 있어도 시공 완료는 바로 완료로 간다(CS 승인을 묻지 않는다)."""
    _login(client, _user())
    oid = _order("CONSTRUCTION")
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["quests"] = [{"stage": "CS", "status": "OPEN", "required_approvals": ["CS"],
                     "team_approvals": {"CS": {"approved": False, "approved_by": None, "approved_at": None}}}]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _attempt(oid)

    resp = client.post(f"/api/orders/{oid}/construction/complete", json={"completion_note": "가짜 마감"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    body = resp.get_json()
    assert (body["success"], body["new_status"], body["data"], body["error"]) == (
        True, "COMPLETED", {"new_status": "COMPLETED"}, None)
    saved = _reload(oid)
    assert (saved.status, saved.erp_stage_code, read_main_stage(saved)) == ("COMPLETED", "COMPLETED", "COMPLETED")
    note = saved.structured_data["workflow"]["history"][-1]
    assert note["stage"] == "COMPLETED" and note["note"].startswith("시공 완료 -> 최종 완료")
    attempt = db_session.query(OrderConstructionAttempt).filter_by(order_id=oid).one()
    assert (attempt.status, attempt.is_current) == ("COMPLETED", False) and attempt.completed_at is not None
    assert "CONSTRUCTION_COMPLETED" in _events(oid)


@pytest.mark.parametrize(("held", "as_open", "code", "message"), [
    (True, False, "HOLD_ACTIVE", HOLD_MESSAGE),
    (False, True, "AS_ACTIVE", AS_OPEN_MESSAGE),
])
def test_construction_complete_blocked_by_hold_or_open_as(client, held, as_open, code, message) -> None:
    _login(client, _user())
    oid = _order("CONSTRUCTION", held=held, as_open=as_open)
    resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
    assert resp.status_code == 409, resp.get_data(as_text=True)
    body = resp.get_json()
    assert (body["success"], body["code"], body["message"], body["error"]) == (False, code, message, message)
    saved = _reload(oid)
    assert read_main_stage(saved) == "CONSTRUCTION" and "CONSTRUCTION_COMPLETED" not in _events(oid)


# ── 2. 시공팀 AS 접수 = 시공 끝 + AS 접수 ───────────────────────────────────────

def _register(client, oid: int) -> dict:
    resp = client.post(f"/api/orders/{oid}/as/register",
                       json={"as_content": "가짜 문짝 처짐", "source_screen": "erp_construction_dashboard"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


@pytest.mark.parametrize("stage", ["CONSTRUCTION", "CS"])
def test_construction_member_as_register_finishes_then_opens_as(client, fake_push, stage) -> None:
    _login(client, _user())
    oid = _order(stage, evidence=False)  # 사진 · 서명 문은 보지 않는다
    body = _register(client, oid)
    assert body["success"] is True and body["main_flow_closed"] is True
    saved = _reload(oid)
    assert read_main_stage(saved) == "COMPLETED" and saved.erp_stage_code == "COMPLETED"
    assert read_as_status(saved) == "RECEIVED" and saved.status == "AS_RECEIVED"
    assert saved.structured_data["workflow"]["history"][-1]["note"] == "시공 끝 + AS 접수 -> 최종 완료"
    assert fake_push == [oid]


def test_held_order_as_register_keeps_stage_and_only_opens_as(client) -> None:
    _login(client, _user())
    oid = _order("CONSTRUCTION", held=True)
    body = _register(client, oid)
    assert body["success"] is True and body["main_flow_closed"] is False
    saved = _reload(oid)
    assert read_main_stage(saved) == "CONSTRUCTION" and read_hold(saved) == "HELD"
    assert read_as_status(saved) == "RECEIVED"


def test_already_completed_order_as_register_only_opens_as(client) -> None:
    _login(client, _user())
    oid = _order("COMPLETED")
    body = _register(client, oid)
    assert body["main_flow_closed"] is False
    saved = _reload(oid)
    assert read_main_stage(saved) == "COMPLETED" and read_as_status(saved) == "RECEIVED"


@pytest.mark.parametrize(("role", "team"), [("STAFF", "CS"), ("ADMIN", "CONSTRUCTION")])
def test_other_registrants_do_not_finish_construction(client, role, team) -> None:
    """대조군 — 시공팀이 아닌 사람(CS · 관리자)의 접수는 단계를 건드리지 않는다."""
    _login(client, _user(role=role, team=team))
    oid = _order("CONSTRUCTION")
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 문짝 처짐"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert "main_flow_closed" not in resp.get_json()
    saved = _reload(oid)
    assert read_main_stage(saved) == "CONSTRUCTION" and read_as_status(saved) == "RECEIVED"


def _mine_hits(worker_id: int, oid: int) -> tuple[bool, bool]:
    """시공 기사의 "내 주문" 판정 두 갈래(파이썬 판정 · SQL 거르기) — 완료 탭이 둘 다 쓴다(시공자 이름 대조)."""
    order = _reload(oid)
    worker = db_session.get(User, worker_id)
    related = is_order_related_to_user(order, worker, scope="construction")
    clause = mine_membership_clause(build_mine_sql_filter(worker, scope="construction"))
    in_sql = db_session.query(Order.id).filter(Order.id == oid, clause).first() is not None
    return related, in_sql


@pytest.mark.parametrize("action", ["complete", "as_register"])
def test_construction_worker_still_sees_own_order_after_finish(client, action) -> None:
    """시공 완료 · 시공팀 AS 접수 뒤에도 시공자 칸이 남아 시공 기사가 완료 탭 · 내 주문에서 자기 주문을 본다.

    시공팀 접수는 접수 바로 앞에서 주문을 완료로 닫는다. 시공자 칸을 비우는 규칙(완료된 주문의 새 AS 접수)을
    닫은 뒤 단계로 판정하면 이름이 지워져 기사가 자기 주문을 잃는다 — 닫기 전 단계(시공)로 판정해야 한다.
    """
    worker = _login(client, _user())
    worker_id, names = worker.id, [worker.name, "가짜보조"]
    oid = _order("CONSTRUCTION", evidence=action == "complete", workers=names)
    assert _mine_hits(worker_id, oid) == (True, True)
    if action == "complete":
        _attempt(oid)
        resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
        assert resp.status_code == 200, resp.get_data(as_text=True)
    else:
        assert _register(client, oid)["main_flow_closed"] is True
    saved = _reload(oid)
    assert read_main_stage(saved) == "COMPLETED"
    assert saved.structured_data["shipment"]["construction_workers"] == names
    assert _mine_hits(worker_id, oid) == (True, True)
    if action == "as_register":  # 비우지 않았으니 접수 취소가 되돌릴 이전 값도 남기지 않는다
        cycle = saved.structured_data["as_lifecycle"]["cycles"][-1]
        assert "construction_workers" not in (cycle.get("pre_register") or {})


# ── 3. AS 가 끝나면 CS 에 남은 주문도 완료로 ─────────────────────────────────────

def _run_as_to_done(client, oid: int) -> None:
    assert client.post(f"/api/orders/{oid}/as/register", json={"as_content": "가짜 하자"}).status_code == 200
    assert client.post(f"/api/orders/{oid}/as/start",
                       json={"reason": "가짜 방문", "description": "가짜 교체"}).status_code == 200
    resp = client.post(f"/api/orders/{oid}/as/complete", json={"note": "가짜 완료"})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def test_as_complete_moves_leftover_cs_order_to_completed(client) -> None:
    _login(client, _user(role="ADMIN", team="CS"))
    oid = _order("CS")
    _run_as_to_done(client, oid)
    saved = _reload(oid)
    assert read_main_stage(saved) == "COMPLETED" and read_as_status(saved) == "COMPLETED"
    assert saved.structured_data["workflow"]["history"][-1]["note"] == "AS 완료 -> 최종 완료(CS 단계 정리)"
    assert _events(oid)[-2:] == ["AS_COMPLETED", "CS_COMPLETED"]


def test_as_complete_leaves_held_cs_order_in_cs(client) -> None:
    _login(client, _user(role="ADMIN", team="CS"))
    oid = _order("CS", held=True)
    _run_as_to_done(client, oid)
    saved = _reload(oid)
    assert read_main_stage(saved) == "CS" and read_as_status(saved) == "COMPLETED"
    assert "CS_COMPLETED" not in _events(oid)


# ── 4. 남은 CS 주문 정리 스크립트 ─────────────────────────────────────────────

def test_close_script_dry_run_changes_nothing_and_prints_no_customer_info(app, capsys) -> None:
    plain, held, as_open = _order("CS"), _order("CS", held=True), _order("CS", as_open=True)
    untouched = _order("CONSTRUCTION")
    result = close_script.run(db_session, apply=False)
    rows = {r["order_id"]: r for r in result["rows"]}
    assert set(rows) == {plain, held, as_open}  # 시공 단계 주문은 대상이 아니다
    assert [rows[i]["close"] for i in (plain, held, as_open)] == [True, False, False]
    assert rows[held]["hold"] is True and rows[as_open]["as_open"] is True
    assert result["closed"] == [] and result["skipped"] == sorted([held, as_open])
    for oid in (plain, held, as_open):
        assert read_main_stage(_reload(oid)) == "CS"
    assert read_main_stage(_reload(untouched)) == "CONSTRUCTION"

    close_script.print_report(result, apply=False)
    out = capsys.readouterr().out
    assert f"#{plain}" in out and "가짜고객" not in out and "010-0000-0000" not in out


def test_close_script_apply_closes_only_free_cs_orders(app) -> None:
    actor = _user(role="ADMIN", team="CS")
    plain, held, as_open = _order("CS"), _order("CS", held=True), _order("CS", as_open=True)
    _attempt(plain, status="READY")
    result = close_script.run(db_session, apply=True, actor_user_id=actor.id)
    assert result["closed"] == [plain] and result["failed"] == []
    assert result["skipped"] == sorted([held, as_open])

    saved = _reload(plain)
    assert (saved.status, saved.erp_stage_code) == ("COMPLETED", "COMPLETED")
    assert saved.structured_data["workflow"]["history"][-1]["note"] == close_script.CLOSE_NOTE
    attempt = db_session.query(OrderConstructionAttempt).filter_by(order_id=plain).one()
    assert (attempt.status, attempt.is_current) == ("COMPLETED", False)
    assert "CS_COMPLETED" in _events(plain)
    assert db_session.query(SecurityLog).filter(
        SecurityLog.message == f"주문 #{plain} {close_script.CLOSE_NOTE}").count() == 1
    for oid in (held, as_open):
        assert read_main_stage(_reload(oid)) == "CS"

    # 다시 돌려도 남은 것만 본다(이미 완료한 주문은 대상이 아니다).
    again = close_script.run(db_session, apply=True, actor_user_id=actor.id)
    assert again["closed"] == [] and {r["order_id"] for r in again["rows"]} == {held, as_open}


def test_close_script_apply_needs_actor(app) -> None:
    with pytest.raises(ValueError):
        close_script.run(db_session, apply=True)
    assert close_script.main(["--apply"]) == 2
