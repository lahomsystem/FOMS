"""재시공 정산 — 관리자 강제 완료로 닫힌 건이 처음 시공 줄에 '재시공 접수' 칩으로 남지 않는다(설계서 2026-12-16-remake-one-item §정산).

강제 완료는 재방문 없이 건을 닫는다(``remake_service.close_on_forced_complete`` — 상태 CLOSED, 재방문 날짜 없음).
접수 칩은 '아직 열려 있는 건'만 말한다. 대조군: 열린 건은 칩이 있고, 재방문까지 해서 정상으로 닫힌 건은 칩 없이 재방문 줄이
정산에 계속 나온다(달이 바뀌어도 — 일부러 넣은 동작). 이름은 지어낸 것.
"""
from __future__ import annotations

import copy

import pytest

from foms.services.installer_pay.remake_lines import remake_open_info, remake_visits_from
from foms.services.orders import remake_service as svc
from foms.services.orders import remake_state as rs
from models import Order

VISIT_DAY = "2026-12-03"


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _order(*, visit: bool) -> Order:
    cycle = {"cycle_id": "c1", "no": 1, "status": rs.RECEIVED, "items": [{"name": "붙박이장 2번", "ref": "idx:0"}],
             "first_installers": {"day": "2026-11-28", "workers": ["김일"]},
             "visit": {"date": VISIT_DAY, "workers": ["이이"]} if visit else {}, "pay": {"amount": 70_000} if visit else {}}
    sd = {"workflow": {"stage": "CONSTRUCTION"}, "remake": {"current_cycle_id": "c1", "cycles": [cycle]}}
    return Order(received_date="2026-11-01", customer_name="가짜고객", status="CONSTRUCTION", is_erp_order=True,
                 erp_stage_code="CONSTRUCTION", structured_data=sd, remake_status=rs.RECEIVED)


def _cycle(order: Order) -> dict:
    return copy.deepcopy(order.structured_data["remake"]["cycles"][0])


def test_open_cycle_has_the_chip() -> None:
    info = remake_open_info(_order(visit=False).structured_data)
    assert [c["no"] for c in info["remake_open"]] == [1]


def test_forced_close_has_no_chip() -> None:
    order = _order(visit=False)
    assert svc.close_on_forced_complete(order, actor_user_id=1) is True
    assert _cycle(order)["status"] == rs.CLOSED
    assert remake_open_info(order.structured_data) == {}


def test_normal_close_keeps_the_visit_line_and_has_no_chip() -> None:
    order = _order(visit=True)
    assert svc.close_on_complete(order, actor_user_id=1) is True
    assert _cycle(order)["status"] == rs.CLOSED
    assert remake_open_info(order.structured_data) == {}
    assert [(v.day, v.workers, v.amount) for v in remake_visits_from(order.structured_data)] == [(VISIT_DAY, ("이이",), 70_000)]
    assert (rs.DONE_KIND, VISIT_DAY) in rs.schedule_rows(order.structured_data)
