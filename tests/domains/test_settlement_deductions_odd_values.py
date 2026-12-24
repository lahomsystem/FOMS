"""모양이 틀린 값이 들어와도 정산 공제가 정해진 답을 내는지 붙든다.

몇몇 답(500 따위)은 좋아서가 아니라 지금 동작이 그래서 그대로 둔다. 사람 · 고객 · 금액은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_deductions_routes import (
    GOOD,
    _assert_refused,
    _entry,
    _issue,
    _left,
    _order,
    _void,
)


@pytest.fixture
def admin(client, app):
    """관리자로 로그인해 둔다."""
    user = _make_user(role="ADMIN")
    _login(client, user)
    return user


def _settlement(order_id: int) -> dict:
    return _left(order_id)["doc"]["settlement"]


def _assert_void_refused_untouched(client, order_id: int, status: int) -> None:
    before = _left(order_id)
    resp = _void(client, order_id)
    assert resp.status_code == status
    assert _left(order_id) == before


# --- 사람 · 팀 ---------------------------------------------------------------
def test_construction_team_name_is_matched_exactly(client, app):
    _login(client, _make_user(role="STAFF", team="construction"))
    assert _issue(client, _order()).status_code == 200


def test_empty_name_is_still_written(client, admin):
    drafter = _make_user(role="STAFF", team="DRAWING")
    drafter.name = ""
    db_session.commit()
    drafter_id, oid = drafter.id, _order()
    resp = _issue(client, oid, {**GOOD, "department": "DRAWING", "charge_to_user_id": drafter_id})
    assert resp.status_code == 200
    entry = _settlement(oid)["deductions"][0]
    assert (entry["charge_to_user_id"], entry["charge_to_name"]) == (drafter_id, "")


# --- 금액 · 사유 · 번호 ---------------------------------------------------------
def test_decimal_text_is_not_an_amount(client, admin):
    _assert_refused(_issue(client, _order(), {**GOOD, "amount": "12.5"}), 400, "청구 금액을 숫자로 입력해주세요.")


def test_very_large_amount_keeps_the_last_digit(client, admin):
    oid = _order()
    assert _issue(client, oid, {**GOOD, "amount": 100_000_000_000_000_001}).status_code == 200
    assert _settlement(oid)["deductions"][0]["amount"] == -100_000_000_000_000_001


def test_number_is_taken_as_an_issue_reason(client, admin):
    oid = _order()
    assert _issue(client, oid, {**GOOD, "reason": 123}).status_code == 200
    assert _settlement(oid)["deductions"][0]["reason"] == "123"


def test_number_is_not_taken_as_a_void_reason(client, admin):
    oid = _order([_entry()])
    before = _left(oid)
    _assert_refused(_void(client, oid, reason=5), 400, "취소 사유를 적어 주세요.")
    assert _left(oid) == before


def test_body_not_marked_as_json_is_not_read(client, admin):
    oid = _order([_entry()])
    resp = client.post(f"/api/orders/{oid}/settlement/deductions/DED-1/void", data='{"reason": "cancel"}')
    _assert_refused(resp, 400, "취소 사유를 적어 주세요.")


def test_stored_number_id_is_matched_as_text(client, admin):
    oid = _order([_entry(7)])
    assert _void(client, oid, "7").status_code == 200
    assert _settlement(oid)["deductions"][0]["voided_at"]


def test_spaces_around_the_number_in_the_address_are_dropped(client, admin):
    oid = _order([_entry()])
    assert _void(client, oid, "%20DED-1%20").status_code == 200


def test_superscript_version_header_is_a_server_error(client, admin):
    oid = _order()
    before = _left(oid)
    assert _issue(client, oid, headers={"If-Match": "²"}).status_code == 500
    assert _left(oid) == before


# --- 저장돼 있던 공제의 모양 ------------------------------------------------------
def test_rows_that_are_not_records_are_skipped(client, admin):
    oid = _order(["DED-1", None, _entry()])
    assert _void(client, oid).status_code == 200
    assert _issue(client, oid).status_code == 200
    assert _settlement(oid)["deductions"][:2] == ["DED-1", None]


def test_empty_void_mark_counts_as_alive(client, admin):
    oid = _order([_entry(voided_at="")])
    assert _void(client, oid).status_code == 200


@pytest.mark.parametrize("settlement", ["글", {"status": "PENDING"}], ids=["글자", "공제_칸_없음"])
def test_void_finds_nothing_in_a_broken_settlement(client, admin, settlement):
    _assert_void_refused_untouched(client, _order(settlement=settlement), 404)


def test_void_on_a_number_instead_of_a_list_is_a_server_error(client, admin):
    _assert_void_refused_untouched(client, _order(settlement={"deductions": 3}), 500)


@pytest.mark.parametrize("deductions", [None, 3])
def test_issue_replaces_a_list_that_is_not_a_list(client, admin, deductions):
    oid = _order(settlement={"note": "남음", "deductions": deductions})
    assert _issue(client, oid).status_code == 200
    settlement = _settlement(oid)
    assert settlement["note"] == "남음"
    assert [entry["amount"] for entry in settlement["deductions"]] == [-30_000]


@pytest.mark.parametrize("broken", ["글", [1]], ids=["글자", "목록"])
def test_issue_replaces_a_broken_settlement(client, admin, broken):
    oid = _order(settlement=broken)
    assert _issue(client, oid).status_code == 200
    settlement = _settlement(oid)
    assert (settlement["status"], settlement["base_cost"], settlement["final_cost"]) == ("ISSUE_RAISED", None, None)
    assert [entry["amount"] for entry in settlement["deductions"]] == [-30_000]


# --- 최종 비용 ---------------------------------------------------------------
def test_true_is_not_a_base_cost(client, admin):
    oid = _order(settlement={"base_cost": True, "deductions": []})
    assert _issue(client, oid).status_code == 200
    assert "final_cost" not in _settlement(oid)


@pytest.mark.parametrize(("old_amount", "final"), [("-1000", -29_900), (-0.5, -29_900.5)], ids=["글자", "소수"])
def test_final_cost_adds_only_numbers(client, admin, old_amount, final):
    oid = _order(settlement={"base_cost": 100, "deductions": [_entry(amount=old_amount)]})
    assert _issue(client, oid).status_code == 200
    assert _settlement(oid)["final_cost"] == final
