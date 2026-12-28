"""AS 비용과 시공 잘못 표시를 저장하는 주소를 옛 코드와 새 코드로 견준다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from foms.areas.as_visits.routes import fault
from foms.areas.as_visits.service.billing import read_billing_decision
from tests.areas.as_visits.visit_pair import (
    add_case,
    ask,
    broken,
    pair,  # noqa: F401 — pytest 가 이름으로 찾는 준비
    staff,  # noqa: F401 — pytest 가 이름으로 찾는 준비
)
from tests.support.users import create_user

PAID = {"type": "paid", "confirmed": True, "amount": 50000, "reason": "부품 값"}
FAILS = [ValueError("맞지 않음"), RuntimeError("멈춤")]


@pytest.mark.parametrize("before", [None, "글자", {"type": "paid", "amount": 3}, PAID, {"confirmed": True}])
@pytest.mark.parametrize("data", [
    {}, {"type": "공짜"}, {"type": "free"}, {"type": " PAID "}, {"type": "paid", "amount": 7000},
    {"type": "paid", "amount": None}, {"type": "paid", "amount": -1}, {"type": "paid", "amount": "많이"},
    {"type": "free", "amount": "많이"}, {"type": "undecided", "reason": " 확인 중 "}, {"type": "free", "reason": "서비스"},
    {"type": "paid", "amount": "0", "reason": "<b>값</b>"}])
def test_billing(pair, staff, before, data):  # noqa: F811 — pytest 준비를 받는다
    add_case(**({} if before is None else {"as_billing": before}))
    left = pair(staff["office"], ask("billing", **data))
    if left.status == 200:
        order = [call[0] for call in left.journal]
        assert order.index("_audit_as") < order.index("_invalidate_shipment_asrec_caches")
        assert order[-1] == "_render_as_billing_badge" and "저장" in order
    else:
        assert left.status == 400 and not left.calls("_audit_as")


def test_billing_of_a_finished_case_is_sealed_again(pair, staff):  # noqa: F811 — pytest 준비를 받는다
    add_case("COMPLETED")
    left = pair(staff["office"], ask("billing", type="paid", amount=9000))
    assert left.document["as_lifecycle"]["cycles"][1]["billing_snapshot"]["amount"] == 9000


@pytest.mark.parametrize("err", FAILS, ids=["409", "500"])
@pytest.mark.parametrize("path", ["billing", "fault"])
def test_failed_save_is_rolled_back(pair, staff, path, err):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    left = pair(staff["office"], broken("_load_order_structured_data_for_update", err),
                ask(path, type="paid", cycle_id="c1", value=True))
    assert left.status == (409 if isinstance(err, ValueError) else 500)
    assert not left.calls("_audit_as") and not left.calls("_invalidate_shipment_asrec_caches")


@pytest.mark.parametrize("path", ["billing", "fault"])
def test_missing_order(pair, staff, path):  # noqa: F811 — pytest 준비를 받는다
    assert pair(staff["office"], ask(path, order_id=9, type="paid", cycle_id="c1", value=True)).status == 404


def test_same_billing_request_twice(app, pair, staff):  # noqa: F811 — pytest 준비를 받는다
    app.config["PROPAGATE_EXCEPTIONS"] = False
    add_case()
    again = ask("billing", key="k", type="paid", amount=1)
    left = pair(staff["office"], again, again)
    assert [status for status, _ in left.answers[1:]] == [200, 500] and len(left.calls("_audit_as")) == 1


@pytest.mark.parametrize("data", [
    {}, {"cycle_id": "c1"}, {"cycle_id": "c1", "value": "yes"}, {"cycle_id": "c1", "value": 3}, {"value": True},
    {"cycle_id": "없음", "value": True}, {"cycle_id": "c1", "value": True}, {"cycle_id": "c1", "value": "false"},
    {"cycle_id": "c0", "value": True}, {"cycle_id": "c1", "value": 1}])
def test_fault(pair, staff, data):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    pair(staff["office"], ask("fault", **data))


def test_fault_on_same_and_off(pair, staff):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    left = pair(staff["office"], *[ask("fault", cycle_id="c1", value=value) for value in (True, True, False)])
    assert [body["data"]["changed"] for _, body in left.answers[1:]] == [True, False, True]
    assert len(left.calls("_audit_as")) == 2


@pytest.mark.parametrize(("role", "team", "status"), [
    ("STAFF", "ACCOUNTING", 200), ("VIEWER", "ACCOUNTING", 200), ("STAFF", "CONSTRUCTION", None),
    ("VIEWER", "CS", None), ("ADMIN", None, 200), ("STAFF", "DRAWING", None)])
def test_who_may_mark_a_fault(pair, staff, role, team, status):  # noqa: F811 — pytest 준비를 받는다
    add_case()
    user = create_user("someone", "홍길동", role=role, team=team)
    left = pair(user.id, ask("fault", cycle_id="c1", value=True))
    assert status in (None, left.status)
    assert left.status in (200, 403)


@pytest.mark.parametrize(("company", "team", "allowed"), [
    (None, "ACCOUNTING", True), (3, "ACCOUNTING", False), (None, "CONSTRUCTION", False)])
def test_accounting_of_another_company_needs_the_right_to_edit(monkeypatch, company, team, allowed):
    """지금은 회계팀이 주문도 고칠 수 있어 가려진 조건이다. 그 권한을 잠시 끄고 본다."""
    monkeypatch.setattr(fault, "can_edit_erp", lambda _user: False)
    user = SimpleNamespace(role="STAFF", team=team, is_active=True, partner_org_id=company)
    assert fault._may_mark_fault(user) is allowed
    assert fault._may_mark_fault(None) is False


@pytest.mark.parametrize(("data", "message"), [
    ({"type": "x"}, r"\(free/paid/undecided 중 하나\)"), ({"type": "free"}, "사유는 필수"),
    ({"type": "paid", "amount": -1}, "0 이상")])
def test_billing_requests_that_are_refused(data, message):
    with pytest.raises(ValueError, match=message):
        read_billing_decision({"shipment": {"as_billing": PAID}}, data)


def test_billing_request_values():
    assert read_billing_decision({}, {"type": " Free ", "reason": " 가 ", "amount": "x"}) == ("free", "가")
    assert read_billing_decision({"shipment": {"as_billing": PAID}}, {"type": "free", "reason": "가"}) == ("free", "가")
    assert read_billing_decision({"shipment": {"as_billing": {"confirmed": True}}}, {"type": "free"}) == ("free", "")
