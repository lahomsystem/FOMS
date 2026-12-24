"""평소 들어오는 값으로 정산 공제의 규칙을 붙든다.

어느 주문에 넣을 수 있는지, 누가 무는지, 어느 공제가 취소되는지, 최종 비용과 저장 영수증이 어떻게 남는지를 본다.
사람 · 고객 · 금액은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import hashlib

import pytest
import time_machine
from sqlalchemy import event

from db import db_session
from models import OrderMutationReadResource, OrderMutationReceipt
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_aggregation import _seed_order
from tests.domains.test_settlement_deductions_routes import (
    GOOD,
    _assert_refused,
    _entry,
    _issue,
    _left,
    _order,
    _view_answer,
    _void,
)
from tests.support.settlement_paths import CHARGE_USER_NOT_FOUND_MSG, patch_target

_OLD_MARK = "2026-11-02T00:00:00+09:00"


@pytest.fixture
def admin(client, app):
    """관리자로 로그인해 둔다."""
    user = _make_user(role="ADMIN")
    _login(client, user)
    return user


def _entries(order_id: int) -> list:
    return _left(order_id)["doc"]["settlement"]["deductions"]


# --- 어느 주문에 되나 ----------------------------------------------------------
@pytest.mark.parametrize(("status", "stage"), [
    ("AS_RECEIVED", "PRODUCTION"),
    ("ON_HOLD", "COMPLETED"),
    ("ON_HOLD", " cs "),
], ids=["상태가_AS", "단계가_완료", "단계_앞뒤_빈칸과_소문자"])
def test_finished_or_as_order_takes_a_deduction(client, admin, status, stage):
    oid = _order(status=status, stage=stage)
    assert _issue(client, oid).status_code == 200
    assert [entry["amount"] for entry in _entries(oid)] == [-30_000]


def test_draft_order_is_not_found(client, admin):
    oid = _seed_order(completion="2026-10-15", customer_name="시험손님가",
                      sd={"meta": {"draft": True}, "settlement": {"deductions": [_entry()]}}).id
    before = _left(oid)
    _assert_refused(_issue(client, oid), 404, "주문을 찾을 수 없습니다.")
    _assert_refused(_void(client, oid), 404, "주문을 찾을 수 없습니다.")
    assert _left(oid) == before


# --- 누가 무나 ---------------------------------------------------------------
def test_deduction_without_a_person_has_no_person_keys(client, admin):
    oid = _order()
    assert _issue(client, oid).status_code == 200
    assert list(_entries(oid)[0]) == ["id", "department", "amount", "reason", "created_at", "created_by"]


def test_customer_charge_ignores_the_person(client, admin):
    oid = _order()
    assert _issue(client, oid, {**GOOD, "charge_to_user_id": 987_654}).status_code == 200
    assert "charge_to_user_id" not in _entries(oid)[0]


def test_team_name_is_trimmed_before_comparing(client, admin):
    seller_id = _make_user(role="STAFF", team=" sales ").id
    oid = _order()
    resp = _issue(client, oid, {**GOOD, "department": "SALES", "charge_to_user_id": seller_id})
    assert resp.status_code == 200
    assert _entries(oid)[0]["charge_to_user_id"] == seller_id


@pytest.mark.parametrize("user_id", [0, False])
def test_zero_is_a_chosen_person_who_does_not_exist(client, admin, user_id):
    oid = _order()
    before = _left(oid)
    resp = _issue(client, oid, {**GOOD, "department": "DRAWING", "charge_to_user_id": user_id})
    _assert_refused(resp, 400, CHARGE_USER_NOT_FOUND_MSG)
    assert _left(oid) == before


# --- 어느 공제가 취소되나 --------------------------------------------------------
def test_reason_length_is_measured_after_trimming(client, admin):
    oid = _order([_entry()])
    assert _void(client, oid, reason=f" {'가' * 500}  ").status_code == 200
    assert _entries(oid)[0]["void_reason"] == "가" * 500


def test_same_number_voids_the_first_one_still_alive(client, admin):
    oid = _order([_entry(amount=-5, voided_at=_OLD_MARK), _entry(amount=-7), _entry(amount=-9)])
    resp = _void(client, oid)
    assert resp.status_code == 200
    assert resp.get_json()["data"]["deduction"]["amount"] == -7
    assert [bool(entry.get("voided_at")) for entry in _entries(oid)] == [True, True, False]


def test_missing_number_is_told_before_a_stale_version(client, admin):
    oid = _order([_entry()])
    before = _left(oid)
    resp = _void(client, oid, "DED-없음", headers={"If-Match": str(before["version"] + 1)})
    _assert_refused(resp, 404, "차감 기록을 찾을 수 없어요.")
    assert _left(oid) == before


def test_void_time_is_korean_time_down_to_microseconds(client, app):
    oid = _order([_entry()])
    utc = datetime.datetime(2026, 12, 16, 5, 0, 0, 123456, tzinfo=datetime.timezone.utc)
    with time_machine.travel(utc, tick=False):
        _login(client, _make_user(role="ADMIN"))
        assert _void(client, oid).status_code == 200
    assert _entries(oid)[0]["voided_at"] == "2026-12-16T14:00:00.123456+09:00"


# --- 최종 비용 ---------------------------------------------------------------
@pytest.mark.parametrize(("base", "final"), [(0.5, -29_999.5), (0, -30_000)], ids=["소수", "영원"])
def test_final_cost_is_counted_for_any_number_base(client, admin, base, final):
    oid = _order(settlement={"base_cost": base, "deductions": []})
    assert _issue(client, oid).status_code == 200
    assert _left(oid)["doc"]["settlement"]["final_cost"] == final


# --- 저장 영수증 ---------------------------------------------------------------
def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _receipt(order_id: int) -> tuple:
    """이 주문에 남은 영수증 하나의 (정책, 범위 해시, 요청 해시, 새로 읽을 화면)."""
    db_session.expire_all()
    resource = db_session.query(OrderMutationReadResource).filter_by(order_id=order_id).one()
    receipt = db_session.query(OrderMutationReceipt).filter_by(
        read_receipt_id=resource.read_receipt_id).one()
    return receipt.policy_id, receipt.scope_hash, receipt.request_hash, resource.changed_cache_families_json


def test_issue_receipt(client, admin):
    oid = _order()
    assert _issue(client, oid).status_code == 200
    # 요청 해시는 정리한 입력을 칸 이름 차례로 적은 글로 만든다.
    body = ('{"amount": -30000, "charge_to_name": null, "charge_to_user_id": null, '
            '"department": "CUSTOMER", "reason": "가상 청구"}')
    assert _receipt(oid) == ("FINANCE_MUTATION", _sha(f"FINANCE_MUTATION:{oid}"), _sha(body),
                             [f"ORDER_DETAIL:{oid}", "ORDERS_INDEX"])


def test_void_receipt(client, admin):
    oid = _order([_entry()])
    assert _void(client, oid).status_code == 200
    body = '{"deduction_id": "DED-1", "reason": "가상 취소"}'
    assert _receipt(oid) == ("SALES_COMMISSION_WRITE", _sha(f"SALES_COMMISSION_WRITE:{oid}"), _sha(body),
                             [f"ORDER_DETAIL:{oid}", "ORDERS_INDEX"])


# --- 거절하거나 실패했을 때 뒤처리 ------------------------------------------------
@pytest.fixture
def aftermath(monkeypatch):
    """되돌리기와 오류 기록이 일어난 차례."""
    steps: list = []

    def note_rollback(_session, _previous):
        steps.append("rollback")

    monkeypatch.setattr(*patch_target("deductions.log"), steps.append)
    event.listen(db_session.session_factory, "after_soft_rollback", note_rollback)
    yield steps
    event.remove(db_session.session_factory, "after_soft_rollback", note_rollback)


@pytest.mark.parametrize(("deductions", "headers", "status", "logged"), [
    ([], {}, 404, False),
    ([_entry()], {"If-Match": "999"}, 409, False),
    (3, {}, 500, True),
], ids=["거절", "버전_어긋남", "뜻밖의_오류"])
def test_rolls_back_first_and_logs_only_unexpected_errors(app, aftermath, deductions, headers, status, logged):
    oid = _order(settlement={"deductions": deductions})
    user_id = _make_user(role="ADMIN").id
    aftermath.clear()
    resp = _view_answer(app, "api_settlement_deduction_void", user_id,
                        {"json": {"reason": "가상 취소"}, "headers": headers}, order_id=oid, ded_id="DED-1")
    assert resp.status_code == status
    # 요청이 끝난 뒤의 정리까지 함께 적히므로 앞부분만 견준다.
    record = [f"settlement deduction write order={oid}"] if logged else []
    assert aftermath == ["rollback", *record]
