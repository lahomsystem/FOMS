"""주문 화면을 열어 둔 채 AS 를 접수해도 그사이 다른 직원이 고친 내용이 남는다(사장님 2026-12-24).

접수는 주문 번호(mutation_version)를 올린다. 화면이 그 새 번호로 곧바로 저장하면 서버는 "최신을 보고 고쳤다"고 여겨 화면에
남은 옛 내용을 받아 준다. 그래서 서버가 접수 바로 앞 번호를 함께 알려 주고, 화면은 그 번호가 자기가 본 번호일 때만 새 번호를 쓴다.
대시보드 표나 출고팀 화면에서 고친 것도 번호를 올려야 화면이 "그사이 바뀌었다"를 안다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.orders import construction_finish_service
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import bump_mutation_version
from models import Order
from tests.contracts.wdcalculator._node_runner import run_wdcalculator_node_check
from tests.domains.test_as_cancel import _login, _order, _reload
from tests.domains.test_as_finish_ask import _dated, _post


def _someone_saves(order_id: int) -> int:
    """다른 직원이 저장해 번호가 하나 오른 것으로 둔다."""
    order = db_session.get(Order, order_id)
    order.mutation_version = (order.mutation_version or 0) + 1
    db_session.commit()
    return order.mutation_version


def test_register_answers_with_the_version_it_started_from(client) -> None:
    _login(client)
    oid = _order()
    before = _someone_saves(oid)
    body = _post(client, oid)
    assert (body["base_mutation_version"], body["mutation_version"]) == (before, before + 1)
    # 열린 AS 를 다시 접수해도 같다
    again = _post(client, oid)
    assert (again["base_mutation_version"], again["mutation_version"]) == (before + 1, before + 2)


def test_finishing_construction_first_does_not_move_the_starting_version(client) -> None:
    """시공 완료까지 함께 하면 번호가 두 번 오른다 — 앞 번호는 그 둘보다 먼저 읽는다."""
    _login(client)
    oid = _dated()
    before = _someone_saves(oid)
    body = _post(client, oid, finish_construction=True)
    assert body["main_flow_closed"] is True
    assert body["base_mutation_version"] == before and body["mutation_version"] > before + 1


def test_installer_register_answers_too(client) -> None:
    _login(client, role="STAFF", team="CONSTRUCTION")
    oid = _dated()
    before = _reload(oid).mutation_version
    assert _post(client, oid)["base_mutation_version"] == before


def test_version_is_read_again_when_finishing_is_refused(client, monkeypatch) -> None:
    """시공 완료가 거절되면 되돌리면서 잠금이 풀린다. 그 틈에 다른 직원이 저장했으면 그 번호가 '접수 바로 앞'이다."""
    _login(client)
    oid = _dated()
    seen = []

    def refused(*_args, **_kwargs):
        db_session.rollback()
        seen.append(_someone_saves(oid))
        raise TransitionError("가짜 거절")

    monkeypatch.setattr(construction_finish_service, "close_main_flow", refused)
    body = _post(client, oid, finish_construction=True)
    assert body["main_flow_closed"] is False
    assert (body["base_mutation_version"], body["mutation_version"]) == (seen[0], seen[0] + 1)


def test_the_register_button_keeps_what_others_saved() -> None:
    """접수 단추를 실제 스크립트로 눌러 본다 — 화면에서 고친 것이 없으면 최신 내용을 다시 읽고, 있으면 저장한다(그사이 남이 고쳤으면 묻는다)."""
    run_wdcalculator_node_check("tests/support/erp_order_as_register_node_checks.js")


# ── 대시보드 · 출고팀 화면에서 고친 것도 번호를 올린다 ─────────────────────────────


def _version(order_id: int) -> int:
    return _reload(order_id).mutation_version


def _set_field(client, order_id: int, field: str, value) -> None:
    """대시보드 표에서 칸 하나를 고친다."""
    resp = client.post("/api/update_order_field", json={"order_id": order_id, "field": field, "value": value})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _set_schedule(client, order_id: int, date: str, time: str = "오전") -> None:
    """출고팀 주문 화면에서 시공일을 정한다."""
    resp = client.post(f"/api/orders/{order_id}/construction-schedule", json={"date": date, "time": time})
    assert resp.status_code == 200, resp.get_data(as_text=True)


@pytest.mark.parametrize(("field", "value"), [
    ("scheduled_date", "2031-05-06"),
    ("measurement_date", "2031-05-06"),
    ("manager_name", "가짜담당"),
    ("construction_workers", ["가짜기사둘"]),
    ("shipping_scheduled_date", "2031-05-05"),
])
def test_dashboard_edits_move_the_version_only_when_the_value_changes(client, field, value) -> None:
    _login(client)
    oid = _order()
    before = _version(oid)
    _set_field(client, oid, field, value)
    assert _version(oid) == before + 1
    _set_field(client, oid, field, value)  # 같은 값을 다시 보내면 바뀐 것이 없다
    assert _version(oid) == before + 1


def test_regional_kind_is_on_the_order_form_too(client) -> None:
    """지방주문 구분도 주문 화면이 저장할 때 함께 보내는 칸이라 번호를 올린다."""
    _login(client)
    oid = _order()
    _reload(oid).is_regional = True
    db_session.commit()
    before = _version(oid)
    _set_field(client, oid, "construction_type", "하우드 시공")
    assert _version(oid) == before + 1
    _set_field(client, oid, "construction_type", "하우드 시공")
    assert _version(oid) == before + 1


@pytest.mark.parametrize(("field", "value"), [("regional_memo", "가짜 메모"), ("measurement_completed", True)])
def test_fields_the_order_form_never_sends_do_not_move_the_version(client, field, value) -> None:
    """주문 화면에 없는 칸이다 — 번호를 올리면 열어 둔 화면이 까닭 없이 "먼저 수정했습니다"라고 묻는다."""
    _login(client)
    oid = _order()
    before = _version(oid)
    _set_field(client, oid, field, value)
    assert _version(oid) == before


def test_moving_the_stage_from_the_dashboard_counts_once(client) -> None:
    """단계는 전환 엔진이 이미 번호를 올린다 — 칸 저장이 또 올리면 한 번 고친 것이 두 번으로 세어진다."""
    _login(client)
    oid = _order(stage="RECEIVED")
    before = _version(oid)
    _set_field(client, oid, "status", "MEASURE")
    assert (_reload(oid).status, _version(oid)) == ("MEASURE", before + 1)


def test_shipment_schedule_moves_the_version_only_when_something_changes(client) -> None:
    _login(client)
    oid = _order()
    before = _version(oid)
    _set_schedule(client, oid, "2031-05-06")
    assert _version(oid) == before + 1
    _set_schedule(client, oid, "2031-05-06")
    assert _version(oid) == before + 1
    _set_schedule(client, oid, "2031-05-06", "오후")
    assert _version(oid) == before + 2


def test_the_count_starts_from_what_the_database_has(client) -> None:
    """대시보드는 주문을 잠그지 않고 읽는다. 읽은 뒤에 다른 저장이 번호를 올렸으면 그 번호에서 하나 더 센다."""
    order = db_session.get(Order, _order())
    db_session.query(Order).filter(Order.id == order.id).update({"mutation_version": 9}, synchronize_session=False)
    bump_mutation_version(order)
    db_session.commit()
    assert _version(order.id) == 10


@pytest.mark.parametrize("change", [
    pytest.param(lambda client, oid: _set_field(client, oid, "scheduled_date", "2031-05-06"), id="dashboard"),
    pytest.param(lambda client, oid: _set_schedule(client, oid, "2031-05-06"), id="shipment"),
])
def test_a_form_opened_before_cannot_put_the_old_date_back(client, change) -> None:
    """먼저 열어 둔 주문 화면이 저장하면 서버가 막는다(화면은 덮어쓸지 묻는다). AS 를 접수해도 마찬가지다."""
    _login(client)
    oid = _order(sd_extra={
        "schedule": {"construction": {"date": "2031-05-01", "time": "오전"}},
        "parties": {"customer": {"name": "가짜고객", "phone": "010-0000-0000"}, "manager": {"name": "가짜영업"}},
        "site": {"address_full": "가짜시 가짜로 1", "address_main": "가짜시 가짜로 1"},
        "items": [{"product_name": "가짜장"}],
    })
    opened = client.get(f"/api/orders/{oid}/structured").get_json()
    seen = opened["mutation_version"]
    change(client, oid)

    def save(version):
        return client.put(f"/api/orders/{oid}/structured", json={"structured_data": opened["structured_data"]},
                          headers={"If-Match": str(version)})

    assert save(seen).status_code == 409
    registered = _post(client, oid)
    assert registered["base_mutation_version"] == seen + 1  # 화면이 본 번호가 아니라서 새 번호를 이어받지 않는다
    assert save(seen).status_code == 409
    assert _reload(oid).structured_data["schedule"]["construction"]["date"] == "2031-05-06"
    # 대조군 — 새 번호로 보내면 받아 준다. 화면이 접수 답의 번호를 그대로 쓰던 때의 고장이 이것이다.
    assert save(registered["mutation_version"]).status_code == 200
    assert _reload(oid).structured_data["schedule"]["construction"]["date"] == "2031-05-01"
