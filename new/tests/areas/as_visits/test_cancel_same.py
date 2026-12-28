"""AS 접수를 취소하는 새 함수가 옛 함수와 똑같이 되돌리고 똑같이 거절하는지 본다."""

from __future__ import annotations

import copy
from functools import partial
from typing import Any

import pytest

from db import db_session
from foms.areas.as_visits.service import cycle_cancel
from models import Order
from tests.areas.as_visits.register_pair import Side, Step, add_order, add_people, compare
from tests.areas.as_visits.service_pair import FINISH, START, VISIT, act, opened, order_log

CANCEL = act("cancel_as_cycle", reason=" 잘못 접수 ", actor_name="이영희")
BILLING = {"amount": 5000, "confirmed": True, "decided_at": "2026-03-01T00:00:00"}
DELIVERY = {"sales_delivery": {"user_id": 3, "assigned_at": "2026-03-01"}, "sales_delivery_method": "parcel"}


@pytest.fixture
def both(app, monkeypatch, caplog):
    """두 코드를 견주는 함수. 1번 사람이 누른다."""
    return partial(compare, app, monkeypatch, caplog, add_people()["office"])


def edit(change: Any) -> Step:
    """앞뒤 명령 사이에 다른 사람이 주문을 고친다. ``change`` 는 (주문, 주문 문서)를 받는다."""
    def step(side: Side) -> tuple[int, Any]:
        with side.app.app_context():
            order = db_session.get(Order, 1)
            sd = copy.deepcopy(order.structured_data)
            sd["shipment"] = sd.get("shipment") or {}
            change(order, sd)
            order.structured_data = sd
            db_session.commit()
        return 0, None

    return step


def forget_before(_order: Order, sd: dict[str, Any]) -> None:
    """접수 전 값을 적기 전에 만든 건처럼 그 칸을 뺀다."""
    life = sd["as_lifecycle"]
    sd["as_lifecycle"] = {**life, "cycles": [
        {key: value for key, value in case.items() if key != "pre_register"} for case in life["cycles"]]}


def refused(left: Any) -> str | None:
    """마지막 명령을 거절한 까닭. 받아들였으면 None."""
    status, body = left.answers[-1]
    return body[1] if status == 409 else None


FIRST = {
    "빈 주문": {},
    "시공자와 비용": {"shipment": {"construction_workers": ["김철수"], "as_billing": BILLING, "as_content": "앞 글",
                             **DELIVERY}},
    "품목마다 나눔": {"shipment": {"construction_workers": ["김철수", "이영희"],
                             "item_workers": {"0": ["김철수"], "1": ["이영희"]}},
                "items": [{"product_name": "붙박이장", "quantity": 1}, {"product_name": "신발장", "quantity": 1}]},
    "방문일": {"schedule": {"as_visit": {"date": "2026-03-01", "time": "10:00", "shipment_recommendation": {"a": 1}}}},
}


@pytest.mark.parametrize("forget", [False, True])
@pytest.mark.parametrize("stage", ["COMPLETED", "PRODUCTION", "SCHEDULED"])
@pytest.mark.parametrize("name", FIRST)
def test_only_case(both, name, stage, forget):
    add_order(stage, **FIRST[name])
    asked = opened(as_worker_names=["홍길동"], shipping_scheduled_date="2026-04-20", sd_hook=order_log("비용 심기"))
    left = both(asked, VISIT, *([edit(forget_before)] if forget else []), CANCEL)
    if refused(left) is None:
        life = left.document["as_lifecycle"]
        assert life["cycles"] == [] and life["current_cycle_id"] is None
        assert life["cancelled_cycles"][0]["cancel_reason"] == "잘못 접수"


@pytest.mark.parametrize("forget", [False, True])
@pytest.mark.parametrize("name", FIRST)
def test_case_after_a_finished_one(both, name, forget):
    add_order(**FIRST[name])
    left = both(opened(received_date="2026-04-01"), VISIT, START, FINISH,
                opened(as_content="<p>또 안 닫힘</p>", received_date="2026-04-08", as_worker_names=["이영희"]),
                *([edit(forget_before)] if forget else []), CANCEL)
    row = left.rows["orders"][0]
    first = left.document["as_lifecycle"]["cycles"]
    assert len(first) == 1 and left.document["as_lifecycle"]["current_cycle_id"] == first[0]["cycle_id"]
    assert (row["as_received_date"], row["as_completed_date"]) == ("2026-04-01", "2026-04-08")


def test_two_cancelled_cases_are_both_kept(both):
    add_order()
    left = both(opened(), CANCEL, opened(as_content="둘째"), CANCEL)
    assert [case["initial_content"] for case in left.document["as_lifecycle"]["cancelled_cycles"]] == [
        "<p>문이 안 닫힘</p>", "둘째"]


@pytest.mark.parametrize("kept", [None, "글", {"a": 1}])
def test_broken_cancelled_list(both, kept):
    add_order()

    def spoil(_order: Order, sd: dict[str, Any]) -> None:
        sd["as_lifecycle"] = {**sd["as_lifecycle"], "cancelled_cycles": kept}

    left = both(opened(), edit(spoil), CANCEL)
    assert len(left.document["as_lifecycle"]["cancelled_cycles"]) == 1


def later_workers(_order: Order, sd: dict[str, Any]) -> None:
    sd["shipment"]["construction_workers"] = ["박도면"]


def later_items(_order: Order, sd: dict[str, Any]) -> None:
    sd["shipment"]["item_workers"] = {"0": ["박도면"]}


def later_shipping(order: Order, _sd: dict[str, Any]) -> None:
    order.shipping_scheduled_date = "2026-05-01"


def later_hold(order: Order, _sd: dict[str, Any]) -> None:
    order.status = "ON_HOLD"


def later_delivery(_order: Order, sd: dict[str, Any]) -> None:
    sd["shipment"].update(sales_delivery={"user_id": 3, "assigned_at": "2026-04-09"},
                          sales_delivery_parcel={"sent_at": "2026-04-09"})


@pytest.mark.parametrize("forget", [False, True])
@pytest.mark.parametrize("change", [later_workers, later_items, later_shipping, later_hold, later_delivery])
def test_changed_after_register(both, change, forget):
    add_order(**FIRST["품목마다 나눔"])
    both(opened(as_worker_names=["홍길동"], shipping_scheduled_date="2026-04-20"), edit(change),
         *([edit(forget_before)] if forget else []), CANCEL)


@pytest.mark.parametrize("billing", [
    BILLING, {**BILLING, "confirmed": False}, {**BILLING, "decided_at": "2026-04-09T00:00:00"}, {"confirmed": True}, None])
def test_billing_when_before_is_unknown(both, billing):
    add_order()

    def decide(_order: Order, sd: dict[str, Any]) -> None:
        sd["shipment"]["as_billing"] = billing

    both(opened(), edit(forget_before), edit(decide), CANCEL)


@pytest.mark.parametrize(("ready", "why"), [
    ((), None), ((START,), cycle_cancel.NOT_RECEIVED_MESSAGE), ((START, FINISH), cycle_cancel.NOT_RECEIVED_MESSAGE)],
                         ids=["접수", "진행", "완료"])
def test_only_received_can_be_cancelled(both, ready, why):
    add_order()
    assert refused(both(opened(), *ready, CANCEL)) == why


def test_nothing_to_cancel(both):
    add_order()
    assert refused(both(CANCEL)) == "취소할 AS 접수가 없습니다."


@pytest.mark.parametrize("reason", ["", " ", None, "가" * 500, "가" * 501], ids=["빈 글", "빈칸", "없음", "500자", "501자"])
def test_reason_length(both, reason):
    add_order()
    both(opened(), act("cancel_as_cycle", reason=reason))


def test_other_case_number_and_version(both):
    add_order()
    asked = partial(act, "cancel_as_cycle", reason="잘못")
    left = both(opened(), asked(cycle_id="다른 건"), asked(expected_version=9), asked(expected_version=2))
    assert [status for status, _ in left.answers] == [200, 409, 409, 200]


def test_right_case_number_and_same_request_twice(both):
    add_order(as_lifecycle={"current_cycle_id": "c1", "cycles": [{
        "cycle_id": "c1", "opened_at": "2026-04-01T00:00:00",
        "transitions": [{"command": "AS_REGISTER", "to_status": "RECEIVED", "to": "RECEIVED"}]}]})
    asked = act("cancel_as_cycle", reason="잘못", cycle_id="c1", idempotency_key="k1", now=None)
    left = both(asked, asked)
    assert [body[0] for _, body in left.answers] == [False, True]


@pytest.mark.parametrize(("status", "owner", "blocks"), [
    ("WAITING", None, True), ("IN_PROGRESS", "지금", True), ("RETURNED", "다른 건", False), ("CONFIRMED", "지금", False)])
def test_open_drawing_request(both, status, owner, blocks):
    add_order()

    def ask_drawing(_order: Order, sd: dict[str, Any]) -> None:
        now = sd["as_lifecycle"]["current_cycle_id"]
        round_ = {"round_id": "r1", "status": status, "cycle_id": now if owner == "지금" else owner}
        sd["as_drawing"] = {"current_round_id": "r1", "rounds": [round_]}

    assert refused(both(opened(), edit(ask_drawing), CANCEL)) == (cycle_cancel.DRAWING_OPEN_MESSAGE if blocks else None)


OLD_LINE = {"id": "a", "type": "memo", "text": "앞선 AS", "by": "홍길동", "ts": "2026-03-01T00:00:00"}


@pytest.mark.parametrize(("line", "blocks"), [
    (OLD_LINE, True), ({**OLD_LINE, "deleted": True}, False), ({**OLD_LINE, "ts": "2026-05-01T00:00:00"}, False),
    ({**OLD_LINE, "ts": "2026-05-01T00:00:00", "legacy": True}, True), ({**OLD_LINE, "ts": None}, True), ("글", False)])
@pytest.mark.parametrize("forget", [False, True])
def test_older_line_without_case(both, line, blocks, forget):
    add_order()

    def write(_order: Order, sd: dict[str, Any]) -> None:
        sd["shipment"]["as_log"] = [line, *(sd["shipment"].get("as_log") or [])]

    left = both(opened(), edit(write), *([edit(forget_before)] if forget else []), CANCEL)
    assert refused(left) == (cycle_cancel.PRIOR_UNKNOWN_MESSAGE if blocks and forget else None)


@pytest.mark.parametrize("stage", ["CS", "AS_RECEIVED", ""])
def test_old_order_without_case_record(both, stage):
    order = add_order(shipment={"as_content": "옛 접수 글", "as_log": [OLD_LINE]})
    order.status = "AS_RECEIVED"
    order.structured_data = {**order.structured_data, "workflow": {"stage": stage}}
    db_session.commit()
    assert (refused(both(CANCEL)) is None) == (stage == "CS")


def test_lines_of_the_case_are_hidden(both):
    add_order()

    def write(_order: Order, sd: dict[str, Any]) -> None:
        now = sd["as_lifecycle"]["current_cycle_id"]
        sd["shipment"]["as_log"] = [
            {**OLD_LINE, "id": "b", "ts": "2026-04-08T04:00:00", "cycle_id": now},
            {**OLD_LINE, "id": "c", "ts": "2026-04-08T04:00:00", "cycle_id": now, "deleted": True, "deleted_by": "홍길동"},
            {**OLD_LINE, "id": "d", "cycle_id": "다른 건"}]

    left = both(opened(), edit(write), act("cancel_as_cycle", reason="잘못"))
    lines = {line["id"]: line for line in left.document["shipment"]["as_log"]}
    assert lines["b"]["deleted_by"] == "시스템" and lines["c"]["deleted_by"] == "홍길동" and "deleted" not in lines["d"]
    assert "cycle_id" not in left.document["shipment"]["as_log"][-1]
