"""정산 공제를 넣고 취소하는 주소 둘이 돌려주는 답과 DB 에 남기는 줄을 붙든다.

돈을 저장하는 주소라, 새 코드가 옛 코드와 똑같이 답하고 똑같이 남기는지 두 코드에서 모두 돌린다.
사람 · 고객 · 금액은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from flask import g
from sqlalchemy import event

from db import db_session
from models import Order, OrderEvent, OrderMutationReceipt, PartnerOrg, SecurityLog, User
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_aggregation import _seed_order
from tests.support.settlement_paths import patch_target

NOW = datetime.datetime(2026, 12, 16, 14, 0, 0, 123000)
STAMP = int(NOW.timestamp() * 1000)
GOOD = {"department": "CUSTOMER", "amount": 30_000, "reason": "가상 청구"}
CONFLICT = "그사이 다른 사람이 이 주문을 저장했어요. 화면을 새로 고친 뒤 다시 해 주세요."


@pytest.fixture
def fixed_clock(monkeypatch):
    clock = SimpleNamespace(datetime=SimpleNamespace(now=lambda: NOW))
    monkeypatch.setattr(*patch_target("deductions.datetime"), clock)


@pytest.fixture
def told(monkeypatch):
    """저장(commit)과 프리랜서 알림이 일어난 차례."""
    steps: list = []

    def note_commit(_session):
        steps.append("commit")

    def note_notify(_db, order_id, deduction, *, voided, actor_user_id):
        steps.append(("notify", order_id, deduction["id"], voided, actor_user_id))
        return 0

    monkeypatch.setattr(*patch_target("deductions.notify"), note_notify)
    event.listen(db_session.session_factory, "after_commit", note_commit)
    yield steps
    event.remove(db_session.session_factory, "after_commit", note_commit)


@pytest.fixture
def broken_commit():
    """켜 둔 동안 저장이 모두 실패한다."""

    def fail(_session):
        raise RuntimeError("저장 실패")

    def turn_on():
        event.listen(db_session.session_factory, "before_commit", fail)

    yield turn_on
    if event.contains(db_session.session_factory, "before_commit", fail):
        event.remove(db_session.session_factory, "before_commit", fail)


def _order(deductions=(), *, settlement=None, **columns) -> int:
    settlement = settlement or {"status": "PENDING", "deductions": list(deductions)}
    return _seed_order(completion="2026-10-15", customer_name="시험손님가",
                       sd={"settlement": settlement}, **columns).id


def _entry(ded_id="DED-1", **extra) -> dict:
    return {"id": ded_id, "department": "DRAWING", "amount": -50_000, "reason": "가상 사유", **extra}


def _issue(client, order_id, body=None, **kwargs):
    return client.post(f"/api/orders/{order_id}/settlement/issue", json=GOOD if body is None else body, **kwargs)


def _void(client, order_id, ded_id="DED-1", reason="가상 취소", **kwargs):
    return client.post(f"/api/orders/{order_id}/settlement/deductions/{ded_id}/void",
                       json={"reason": reason}, **kwargs)


def _left(order_id) -> dict:
    """이 주문에 남은 것. 거절이나 실패 뒤에는 처음과 똑같아야 한다."""
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    return {
        "doc": order.structured_data,
        "version": order.mutation_version,
        "events": db_session.query(OrderEvent).filter(OrderEvent.order_id == order_id).count(),
        "receipts": db_session.query(OrderMutationReceipt).count(),
        "logs": [m for (m,) in db_session.query(SecurityLog.message) if m.startswith(f"주문 #{order_id} ")],
    }


def _assert_refused(resp, status, message, code=None):
    expected = {"success": False, "data": None, "error": message, "message": message}
    if code:
        expected["code"] = code
    assert (resp.status_code, resp.get_json()) == (status, expected)


def _view_answer(app, name, user_id, body, **url):
    """앞뒤에 붙은 공용 처리(권한 문 · 500 글 바꾸기) 없이 view 만 불러 받은 답."""
    view = app.view_functions[f"erp_orders_completion.{name}"]
    with app.test_request_context("/", method="POST", **body):
        g.current_user = db_session.get(User, user_id)
        return app.make_response(view(**url))


# --- 누가 할 수 있나 ---------------------------------------------------------
@pytest.mark.parametrize("call", [_issue, _void])
def test_signed_out_is_told_to_log_in(client, app, call):
    oid = _order([_entry()])
    before = _left(oid)
    _assert_refused(call(client, oid), 401, "로그인이 필요합니다.")
    assert _left(oid) == before


def test_construction_team_cannot_issue_even_on_a_missing_order(client, app):
    _login(client, _make_user(role="STAFF", team="CONSTRUCTION"))
    _assert_refused(_issue(client, 987_654, {}), 403, "시공팀은 비용 청구를 등록할 수 없습니다.")


def _partner() -> User:
    org = PartnerOrg(name="합성 협력사")
    db_session.add(org)
    db_session.flush()
    user = User(username="partner_accounting", password="x", role="PARTNER", team="ACCOUNTING",
                name="시험협력사직원", is_active=True, partner_org_id=org.id)
    db_session.add(user)
    db_session.commit()
    return user


@pytest.mark.parametrize("make_user", [_partner, lambda: _make_user(role="STAFF", team="CS")])
def test_only_our_accounting_and_admin_can_void(app, make_user):
    oid = _order([_entry()])
    user_id = make_user().id
    before = _left(oid)
    resp = _view_answer(app, "api_settlement_deduction_void", user_id, {"json": {}}, order_id=oid, ded_id="DED-1")
    _assert_refused(resp, 403, "회계팀과 관리자만 차감을 취소할 수 있어요.")
    assert _left(oid) == before


def test_an_account_no_longer_used_counts_as_signed_out(app):
    user = _make_user(role="ADMIN")
    user.is_active = False
    db_session.commit()
    oid, user_id = _order([_entry()]), user.id
    for name, url in (("api_settlement_issue", {}), ("api_settlement_deduction_void", {"ded_id": "DED-1"})):
        resp = _view_answer(app, name, user_id, {"json": {}}, order_id=oid, **url)
        _assert_refused(resp, 401, "로그인이 필요합니다.")


# --- 거절 차례 ---------------------------------------------------------------
DEPARTMENT = "귀속 대상이 올바르지 않습니다. (SALES, DRAWING, PRODUCTION, CONSTRUCTION, CUSTOMER)"


@pytest.mark.parametrize(("body", "message"), [
    ({}, DEPARTMENT),
    ({"department": "CS", "amount": "글자"}, DEPARTMENT),
    ([1], DEPARTMENT),
    ({"department": " sales "}, "청구 금액을 입력해주세요."),
    ({"department": "SALES", "amount": ""}, "청구 금액을 숫자로 입력해주세요."),
    ({"department": "SALES", "amount": [1], "reason": " "}, "청구 금액을 숫자로 입력해주세요."),
    ({"department": "SALES", "amount": 1, "reason": " ", "charge_to_user_id": "글자"}, "사유를 입력해주세요."),
    ({"department": "SALES", "amount": 1, "reason": "가", "charge_to_user_id": "글자"},
     "귀속 인원이 올바르지 않습니다."),
    ({"department": "SALES", "amount": 1, "reason": "가", "charge_to_user_id": 987_654},
     "선택한 사람을 이 부서에서 찾을 수 없어요."),
    ({"department": "SALES", "amount": 1, "reason": "가"}, "영업 귀속 차감은 사람을 골라야 해요."),
])
def test_first_problem_is_the_one_shown(client, app, body, message):
    oid = _order()
    before = _left(oid)
    _login(client, _make_user(role="ADMIN"))
    _assert_refused(_issue(client, oid, body), 400, message)
    assert _left(oid) == before


def test_missing_order_comes_before_bad_input(client, app):
    _login(client, _make_user(role="ADMIN"))
    deleted = _order(deleted_at="2026-11-01T00:00:00")
    not_done = _order(status="PRODUCTION", stage="PRODUCTION")
    for oid in (987_654, deleted):
        _assert_refused(_issue(client, oid, {}), 404, "주문을 찾을 수 없습니다.")
        _assert_refused(_void(client, oid), 404, "주문을 찾을 수 없습니다.")
        _assert_refused(_void(client, oid, reason=" "), 400, "취소 사유를 적어 주세요.")
    _assert_refused(_issue(client, not_done, {}), 400, "완료·AS 건에만 비용 청구를 등록할 수 있습니다.")


def test_void_refusals_leave_the_order_alone(client, app):
    oid = _order([_entry(voided_at="2026-11-02T00:00:00+09:00")])
    before = _left(oid)
    _login(client, _make_user(role="ADMIN"))
    _assert_refused(_void(client, oid), 409, "이미 취소한 차감이에요.")
    _assert_refused(_void(client, oid, "DED-없음"), 404, "차감 기록을 찾을 수 없어요.")
    _assert_refused(_void(client, oid, reason="가" * 501), 400, "취소 사유는 500자까지 적을 수 있어요.")
    assert _left(oid) == before


# --- 넣기 --------------------------------------------------------------------
@pytest.mark.parametrize(("raw", "saved"), [
    (18_000, -18_000), (-18_000, -18_000), ("18000", -18_000), (12.7, -12), (True, -1), (0, 0), ("１２", -12),
])
def test_amount_is_saved_as_a_minus(client, app, raw, saved):
    oid = _order()
    _login(client, _make_user(role="ADMIN"))
    assert _issue(client, oid, {**GOOD, "amount": raw}).status_code == 200
    assert _left(oid)["doc"]["settlement"]["deductions"][0]["amount"] == saved


def test_issue_answer_and_everything_it_leaves(client, app, fixed_clock, told):
    drafter = _make_user(role="STAFF", team="DRAWING")
    actor = _make_user(role="STAFF", team="CS")
    drafter_id, drafter_name, actor_id, actor_name = drafter.id, drafter.name, actor.id, actor.name
    oid = _order(settlement={"base_cost": 100_000, "deductions": [
        _entry("DED-A", voided_at="2026-11-02T00:00:00+09:00"), _entry("DED-B")]})
    start = _left(oid)
    told.clear()
    _login(client, actor)

    resp = _issue(client, oid, {"department": "drawing", "amount": 30_000, "reason": f" {'가' * 60} ",
                                "charge_to_user_id": str(drafter_id)})

    left = _left(oid)
    settlement = left["doc"]["settlement"]
    ded_id = f"DED-{oid}-{STAMP}"
    entry = settlement["deductions"][-1]
    assert list(entry.items()) == [
        ("id", ded_id), ("department", "DRAWING"), ("amount", -30_000), ("reason", "가" * 60),
        ("created_at", NOW.isoformat()), ("created_by", actor_name),
        ("charge_to_user_id", drafter_id), ("charge_to_name", drafter_name)]
    assert (settlement["status"], settlement["final_cost"]) == ("ISSUE_RAISED", 20_000)
    assert left["version"] == start["version"] + 1 and left["receipts"] == start["receipts"] + 1
    assert resp.status_code == 200 and resp.headers["Cache-Control"] == "private, no-store"
    assert resp.get_json() == {
        "success": True, "message": "비용 청구가 등록되었습니다.", "deduction_id": ded_id, "settlement": settlement,
        "data": {"deduction_id": ded_id, "settlement": settlement, "mutation_version": left["version"]},
        "error": None}
    row = db_session.query(OrderEvent).filter(OrderEvent.order_id == oid).one()
    assert (row.event_type, row.created_by_user_id) == ("SETTLEMENT_ISSUE_RAISED", actor_id)
    assert list(row.payload.items()) == [
        ("department", "DRAWING"), ("amount", -30_000), ("reason", "가" * 60), ("created_by", actor_name),
        ("deduction_id", ded_id), ("charge_to_user_id", drafter_id), ("charge_to_name", drafter_name)]
    assert left["logs"] == [f"주문 #{oid} 비용 청구: DRAWING {drafter_name}({drafter_id}) -30000원 - {'가' * 50}"]
    assert told[:2] == ["commit", ("notify", oid, ded_id, False, actor_id)]


def test_same_millisecond_gets_the_next_number(client, app, fixed_clock):
    oid = _order()
    _login(client, _make_user(role="ADMIN"))
    numbers = [_issue(client, oid).get_json()["deduction_id"] for _ in range(3)]
    assert numbers == [f"DED-{oid}-{STAMP + step}" for step in range(3)]


def test_missing_settlement_is_filled_in(client, app):
    order = _seed_order(completion="2026-10-15", customer_name="시험손님가")
    oid = order.id
    _login(client, _make_user(role="ADMIN"))
    assert _issue(client, oid).status_code == 200
    settlement = _left(oid)["doc"]["settlement"]
    assert list(settlement) == ["status", "base_cost", "deductions", "final_cost"]
    assert (settlement["status"], settlement["base_cost"], settlement["final_cost"]) == ("ISSUE_RAISED", None, None)


# --- 취소 --------------------------------------------------------------------
def test_void_answer_and_everything_it_leaves(client, app, told):
    actor = _make_user(role="STAFF", team="ACCOUNTING")
    actor_id, actor_name = actor.id, actor.name
    oid = _order(settlement={"base_cost": 100_000, "final_cost": 40_000, "status": "ISSUE_RAISED", "deductions": [
        _entry(charge_to_user_id=77, charge_to_name="시험직원가"), _entry("DED-2", amount=-10_000)]})
    start = _left(oid)
    told.clear()
    _login(client, actor)

    resp = _void(client, oid, reason=f" {'나' * 60} ")

    left = _left(oid)
    settlement = left["doc"]["settlement"]
    entry = settlement["deductions"][0]
    assert list(entry)[-4:] == ["voided_at", "voided_by", "voided_by_name", "void_reason"]
    assert entry["voided_at"].endswith("+09:00")
    assert (entry["voided_by"], entry["voided_by_name"], entry["void_reason"]) == (actor_id, actor_name, "나" * 60)
    assert (settlement["status"], settlement["final_cost"]) == ("ISSUE_RAISED", 90_000)
    assert left["version"] == start["version"] + 1
    assert resp.status_code == 200 and resp.headers["Cache-Control"] == "private, no-store"
    assert resp.get_json() == {"success": True, "error": None, "data": {
        "deduction": entry, "settlement": settlement, "mutation_version": left["version"]}}
    row = db_session.query(OrderEvent).filter(OrderEvent.order_id == oid).one()
    assert (row.event_type, row.created_by_user_id) == ("SETTLEMENT_DEDUCTION_VOIDED", actor_id)
    assert list(row.payload.items()) == [
        ("deduction_id", "DED-1"), ("amount", -50_000), ("department", "DRAWING"), ("reason", "나" * 60),
        ("charge_to_user_id", 77)]
    assert left["logs"] == [f"주문 #{oid} 차감 취소: DRAWING 시험직원가(77) -50000원 - {'나' * 50}"]
    assert told[:2] == ["commit", ("notify", oid, "DED-1", True, actor_id)]


# --- 버전 --------------------------------------------------------------------
@pytest.mark.parametrize("call", [_issue, _void])
def test_someone_else_saved_first(client, app, told, call):
    oid = _order([_entry()])
    before = _left(oid)
    _login(client, _make_user(role="ADMIN"))
    resp = call(client, oid, headers={"If-Match": f' "{before["version"] + 1}" '})
    _assert_refused(resp, 409, CONFLICT, "REVISION_CONFLICT")
    assert _left(oid) == before
    assert not [step for step in told if step != "commit"], "저장하지 못했으면 알리지 않는다"


@pytest.mark.parametrize("header", ["", '""', "abc", 'W/"999"', "-1"])
def test_unreadable_version_is_not_checked(client, app, header):
    oid = _order()
    _login(client, _make_user(role="ADMIN"))
    assert _issue(client, oid, headers={"If-Match": header}).status_code == 200


def test_matching_version_is_accepted(client, app):
    oid = _order([_entry()])
    version = _left(oid)["version"]
    _login(client, _make_user(role="ADMIN"))
    assert _issue(client, oid, headers={"If-Match": f'"{version}"'}).status_code == 200
    assert _void(client, oid, headers={"If-Match": str(version + 1)}).status_code == 200


# --- 저장하다 실패했을 때 ------------------------------------------------------
VIEWS = [
    ("api_settlement_issue", {}, GOOD, "비용 청구를 저장하지 못했어요."),
    ("api_settlement_deduction_void", {"ded_id": "DED-1"}, {"reason": "가상 취소"}, "차감을 취소하지 못했어요."),
]


@pytest.mark.parametrize(("name", "url", "body", "message"), VIEWS)
def test_failed_commit_leaves_nothing_and_tells_no_one(app, told, broken_commit, name, url, body, message):
    oid, user_id = _order([_entry()]), _make_user(role="ADMIN").id
    before = _left(oid)
    told.clear()
    broken_commit()
    resp = _view_answer(app, name, user_id, {"json": body}, order_id=oid, **url)
    _assert_refused(resp, 500, message)
    assert _left(oid) == before
    assert told == []


def test_endless_amount_is_a_server_error(client, app):
    """`1e400` 은 숫자로 읽히지만 정수가 되지 못한다. 400 이 아니라 500 이고, 500 글은 공용 글로 바뀐다."""
    oid, user = _order(), _make_user(role="ADMIN")
    user_id, before = user.id, _left(oid)
    endless = {"content_type": "application/json",
               "data": '{"department": "CUSTOMER", "amount": 1e400, "reason": "가상"}'}
    resp = _view_answer(app, "api_settlement_issue", user_id, endless, order_id=oid)
    _assert_refused(resp, 500, "비용 청구를 저장하지 못했어요.")
    _login(client, db_session.get(User, user_id))
    resp = client.post(f"/api/orders/{oid}/settlement/issue", **endless)
    assert resp.status_code == 500 and resp.get_json()["error"]["code"] == "INTERNAL_ERROR"
    assert _left(oid) == before
