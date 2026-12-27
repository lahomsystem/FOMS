"""영업 택배 주소를 옛 코드와 새 코드로 견준다."""

from __future__ import annotations

import copy

import pytest

from foms.api.cs import as_orders
from foms.areas.as_visits.queries import measurement_ref
from foms.areas.as_visits.service import sales_delivery as service
from foms.services.orders import as_log as old_log
from tests.areas.as_visits.link_pair import (
    FREELANCER,
    add_as,
    add_freelancer,
    add_measure,
    broken,
    deliver,
    edited,
    emptied,
    office,  # noqa: F401 — pytest 가 이름으로 찾는 준비
    pair,  # noqa: F401 — pytest 가 이름으로 찾는 준비
)
from tests.support.as_visits_paths import name_in
from tests.areas.as_visits.register_pair import NOW, new_log

DAY, NEXT = "2026-05-05", "2026-05-12"
AUDIT = "_audit_as"
CLEARED_CACHE = "_invalidate_shipment_asrec_caches"
FAILS = [ValueError("맞지 않음"), RuntimeError("멈춤")]
ACTIONS = ("assign", "reassign", "ack", "unassign", "deliver", "undeliver", "set_manager", "parcel", "parcel_cancel")
LINK = {"ref_order_id": 2, "ref_date": DAY, "ref_manager": "박실측", "status": "assigned"}


def _texts(left):
    return [line["text"] for line in left.document["shipment"].get("as_log", []) if line["type"] == "system"]


def _link(left):
    return left.document["shipment"].get("sales_delivery_link")


@pytest.fixture
def managers(monkeypatch):
    """전달 담당으로 고를 수 있는 사람은 이영희 하나다."""
    from foms.services.orders import sales_delivery_staff

    monkeypatch.setattr(sales_delivery_staff, "load_erp_shipment_settings",
                        lambda: {"measurement_manager": [{"name": "이영희"}, {"name": "박실측"}]})


def _assigned(user_id):
    """실측 주문에 배정한 AS 주문."""
    add_as(user_id, shipment={"sales_delivery_link": dict(LINK)})
    add_measure(DAY)


def _moved(_order, document):
    document["schedule"]["measurement"]["date"] = NEXT


@pytest.mark.parametrize("action", ACTIONS)
def test_every_action(pair, office, managers, action):  # noqa: F811 — pytest 준비를 받는다
    _assigned(office)
    ref = add_measure(NEXT, DAY, manager="이영희")
    left = pair(office, deliver(action, ref, manager_name="이영희", carrier=" 가짜택배 ", tracking_no="1" * 70))
    assert left.status == 200 and len(left.calls(AUDIT)) == 1 and len(left.calls(CLEARED_CACHE)) == 1
    assert left.journal[-1] != ("되돌리기",)


@pytest.mark.parametrize("action", ACTIONS)
def test_every_action_without_a_link(pair, office, managers, action):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    left = pair(office, deliver(action, add_measure(DAY), manager_name="이영희"))
    needs_link = action in ("reassign", "ack", "deliver", "undeliver", "set_manager")
    assert left.status == (409 if needs_link else 200)
    assert bool(left.calls(AUDIT)) == (not needs_link and action != "unassign")


@pytest.mark.parametrize("action", ACTIONS)
def test_link_is_gone_after_the_lock(pair, office, managers, action):  # noqa: F811 — pytest 준비를 받는다
    _assigned(office)
    left = pair(office, emptied, deliver(action, 2, manager_name="이영희"))
    assert left.status == (409 if action in ("ack", "deliver", "undeliver") else 200)


@pytest.mark.parametrize("err", FAILS, ids=["409", "500"])
def test_failed_save_is_rolled_back(pair, office, err):  # noqa: F811 — pytest 준비를 받는다
    _assigned(office)
    left = pair(office, broken("_load_order_structured_data_for_update", err), deliver("deliver"))
    assert left.status == (409 if isinstance(err, ValueError) else 500)
    assert not left.calls(AUDIT) and not left.calls(CLEARED_CACHE)
    assert any("sales-delivery mutation failed (order=1, action=deliver)" in line[2] for line in left.logs)


def test_same_request_twice(app, pair, office):  # noqa: F811 — pytest 준비를 받는다
    app.config["PROPAGATE_EXCEPTIONS"] = False
    _assigned(office)
    left = pair(office, deliver("deliver", key="k"), deliver("deliver", key="k"))
    assert [status for status, _ in left.answers[1:]] == [200, 500]


def test_steps_that_repeat(pair, office, managers):  # noqa: F811 — pytest 준비를 받는다
    _assigned(office)
    left = pair(office, deliver("set_manager", manager_name="이영희"), deliver("set_manager", manager_name="이영희"),
                deliver("deliver"), deliver("deliver"), deliver("set_manager", manager_name="박실측"),
                deliver("undeliver"), deliver("undeliver"), deliver("unassign"), deliver("unassign"),
                deliver("parcel", carrier="가짜택배"), deliver("parcel", carrier="가짜택배", tracking_no="12"),
                deliver("parcel_cancel"), deliver("parcel"))
    assert left.answers[5][0] == 409 and len(left.calls(AUDIT)) == 10
    assert _texts(left) == ["전달 담당 변경: 박실측 → 이영희", "전달 완료", "전달 배정 해제", "택배 전환: 가짜택배", "택배 전환"]


@pytest.mark.parametrize("action", ["ack", "deliver", "assign", "reassign"])
def test_moved_measurement_date(pair, office, action):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_measure(written=DAY)
    left = pair(office, deliver("assign", ref), edited(ref, _moved), deliver(action))
    assert left.status == 200 and NEXT in str(left.body)


@pytest.mark.parametrize("ref", [99, "없음", None])
def test_order_behind_the_link_is_gone(pair, office, ref):  # noqa: F811 — pytest 준비를 받는다
    add_as(office, shipment={"sales_delivery_link": {**LINK, "ref_order_id": ref}})
    pair(office, *[deliver(action) for action in ("ack", "deliver", "undeliver", "assign", "unassign")])


@pytest.mark.parametrize(("data", "status"), [
    ({}, 400), ({"action": "보냄"}, 400), ({"action": "assign"}, 400), ({"action": "assign", "ref": "둘"}, 400),
    ({"action": "assign", "ref": 1}, 400), ({"action": "assign", "ref": 99}, 404), ({"action": "assign", "ref": 2}, 400),
    ({"action": "assign", "ref": 3}, 404), ({"action": "assign", "ref": 4}, 400), ({"action": "ack"}, 409),
    ({"action": "assign", "ref": 4, "order_id": 99}, 404)])
def test_requests_that_change_nothing(pair, office, data, status):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    add_measure(written="미정")
    edited(add_measure(DAY), lambda order, _document: setattr(order, "status", "DELETED"))(None)
    add_measure(DAY, manager={"name": FREELANCER})
    add_freelancer(1)
    left = pair(office, deliver(**data))
    assert left.status == status and not left.calls(AUDIT)


@pytest.mark.parametrize("name", [None, "", "홍길동"])
def test_manager_who_cannot_be_picked(pair, office, managers, name):  # noqa: F811 — pytest 준비를 받는다
    _assigned(office)
    assert pair(office, deliver("set_manager", manager_name=name)).status == 400


@pytest.mark.parametrize("action", ["assign", "reassign"])
@pytest.mark.parametrize("ref", [2, None])
def test_unreadable_order_looks_missing(pair, office, action, ref):  # noqa: F811 — pytest 준비를 받는다
    _assigned(office)
    left = pair(add_freelancer(1), deliver(action, ref), deliver(action, 99))
    hidden, missing = left.answers[1:]
    assert hidden == missing and hidden[0] == 404
    assert DAY not in str(hidden) and "박실측" not in str(hidden)


@pytest.mark.parametrize("shipment", [
    {}, {"sales_delivery_link": LINK}, {"sales_delivery_link": {**LINK, "status": "delivered"}},
    {"sales_delivery_link": {**LINK, "ref_manager": None}}, {"sales_delivery_method": "parcel"}])
@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("filled", [True, False])
def test_change_itself(monkeypatch, shipment, action, filled):
    monkeypatch.setattr(as_orders, "now_utc_naive", lambda: NOW)
    monkeypatch.setattr(service, "now_utc_naive", lambda: NOW)
    for module in (old_log, new_log):
        monkeypatch.setattr(module, "new_as_log_id", lambda: "al_1")
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
    values = {"ref_order_id": 7, "ref_date": NEXT, "ref_manager": "이영희", "ref_current_date": NEXT, "user_id": 1,
              "user_name": "홍길동", "carrier": "가짜택배" if filled else None, "tracking_no": "12" if filled else None}
    results = []
    for change in (as_orders._apply_sales_delivery, service.apply_sales_delivery):
        document = {"shipment": copy.deepcopy(shipment)}
        refused = None
        try:
            change(document, action=action, **values)
        except ValueError as err:
            refused = str(err)
        results.append((refused, document))
    assert results[0] == results[1]


@pytest.mark.parametrize("name", ["_iso_date_text", "_ref_measurement_date", "_ref_measurement_manager",
                                  "_current_measurement_date"])
def test_moved_readers_are_the_ones_the_old_code_had(name):
    assert getattr(measurement_ref, name_in(measurement_ref, name)).__code__.co_code == getattr(as_orders, name).__code__.co_code
