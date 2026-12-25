"""출고 일정판 14일 집계 — 옛 함수와 새 함수에 같은 주문을 넣어 견준다."""

from __future__ import annotations

import datetime
import logging
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.ship_board.service import read_model as new
from foms.services import shipment_read_model as old
from tests.areas.ship_board import in_order

START, END = datetime.date(2031, 5, 1), datetime.date(2031, 5, 14)
WORKERS = {"나래": {"name": "나래"}, "가온": {"name": "가온"}}
SEPARATE = {"바다지사": "partner", "행거집": "outsource"}
HANGER = "00000000-0000-4000-8000-0000000000b2"


def _order(oid: int, days: Any = ("2031-05-06",), workers: Any = ("나래",), *, status: str = "CONSTRUCTION",
           visits: Any = (), again: Any = (), more: dict | None = None, shipment: dict | None = None, items: Any = None,
           **columns: Any) -> SimpleNamespace:
    """패널 주문 하나. ``visits`` 는 AS 방문일, ``again`` 은 재시공 재방문 날이다."""
    dates = [SimpleNamespace(kind=kind, date=day)
             for kind, group in (("construction", days), ("as_visit", visits), ("remake_visit", again)) for day in group]
    sd = {"items": items or [{"product_name": "장", "spec_width": "1200", "uid": f"u{oid}"}],
          "shipment": {"construction_workers": list(workers), **(shipment or {})}, **(more or {})}
    return SimpleNamespace(**{
        "id": oid, "status": status, "erp_stage_code": "CONSTRUCTION", "is_erp_order": True, "is_regional": False,
        "shipping_scheduled_date": None, "scheduled_date": None, "schedule_dates": dates, "structured_data": sd, **columns})


def _orders() -> list[SimpleNamespace]:
    late_as = {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "received_date": "2031-05-02"}]}}
    return [
        _order(1),
        _order(2, workers=("가온", " 나래 ", "", "모르는이름")),
        _order(3, days=("2031-05-01", "2031-05-14", "2031-04-30", "2031-05-15")),
        _order(4, days=("날짜아님", "2031-05-08")),
        _order(5, days=(20310508, "2031-5-9")),
        _order(6, workers=("바다지사",)),
        _order(7, workers=("나래", "행거집"), shipment={"separate_items": [HANGER]},
               items=[{"product_name": "장", "spec_width": "1200", "uid": "00000000-0000-4000-8000-0000000000a1"},
                      {"product_name": "행거", "spec_width": "900", "uid": HANGER}]),
        _order(8, status="AS_RECEIVED", erp_stage_code="COMPLETED", days=("2031-05-07",), visits=("2031-05-09", "2031-06-01")),
        _order(9, status="AS_RECEIVED", days=("2031-05-06",), visits=("2031-05-06", "2031-05-10")),
        _order(10, status="AS_RECEIVED", erp_stage_code="COMPLETED", days=("2031-05-01", "2031-05-08"), more=late_as,
               shipment={"main_installers": ["가온"]}),
        _order(11, status="AS_RECEIVED", visits=("2031-05-06",), shipment={"sales_delivery": True}),
        _order(12, again=("2031-05-06", "2031-05-11")),
        _order(13, days=(), again=("2031-05-12",)),
        _order(14, days=("2031-05-13",), is_regional=True, shipping_scheduled_date="2031-05-13"),
        _order(15, schedule_dates=None, scheduled_date="2031-05-03"),
        _order(16, days=("2031-05-05",), workers=()),
    ]


def _both_counts(orders: list[Any], separate_map: Any = None) -> dict:
    args = (orders, START, END, WORKERS, separate_map)
    answer = new.compute_shipment_panel_aggregates(*args)
    assert in_order(answer) == in_order(old.compute_shipment_panel_aggregates(*args))
    return answer


@pytest.mark.parametrize("remake", ["false", "true"])
@pytest.mark.parametrize("separate_map", [None, {}, SEPARATE])
def test_counts_same_as_old(monkeypatch: pytest.MonkeyPatch, remake: str, separate_map: Any) -> None:
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", remake)
    _both_counts(_orders(), separate_map)
    for order in _orders():
        _both_counts([order], separate_map)


def test_window_edges_count_and_outside_does_not() -> None:
    answer = _both_counts([_orders()[2]])

    assert sorted(answer["construction_counts"]) == ["2031-05-01", "2031-05-14"]
    assert sorted(answer["spec_units_by_date"]) == ["2031-05-01", "2031-05-14"]


def test_separate_row_leaves_the_crew_and_units() -> None:
    answer = _both_counts([_orders()[5], _orders()[6]], SEPARATE)

    assert answer["separate_counts"] == {"2031-05-06": 1} and answer["construction_counts"] == {"2031-05-06": 1}
    assert answer["assigned_workers_by_date"] == {"2031-05-06": ["나래"]}
    assert answer["spec_units_by_date"] == {"2031-05-06": 4.0}


def test_as_again_day_is_counted_once_as_as() -> None:
    answer = _both_counts([_orders()[9]], {})

    assert answer["as_visit_counts"] == {"2031-05-08": 1} and answer["construction_counts"] == {"2031-05-01": 1}
    assert set(answer["spec_units_by_date"]) == {"2031-05-01", "2031-05-08"}


def test_remake_visit_counts_only_when_switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "true")
    assert _both_counts([_orders()[12]], SEPARATE)["construction_counts"] == {"2031-05-12": 1}
    assert _both_counts([_orders()[11]])["construction_counts"] == {"2031-05-06": 1, "2031-05-11": 1}
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "false")
    assert _both_counts([_orders()[12]], SEPARATE)["construction_counts"] == {}


def test_remake_visit_of_a_separate_crew_still_counts_as_construction(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "true")
    answer = _both_counts([_order(17, days=(), workers=("바다지사",), again=("2031-05-12",))], SEPARATE)

    assert answer["construction_counts"] == {"2031-05-12": 1} and answer["separate_counts"] == {}


def test_visit_day_left_on_an_order_that_is_not_as_is_not_counted() -> None:
    assert _both_counts([_order(18, visits=("2031-05-09",))])["as_visit_counts"] == {}


def test_nameless_worker_setting_is_never_assigned() -> None:
    args = ([_order(19, workers=("", " ", "나래"))], START, END, {**WORKERS, "": {"name": ""}})
    answer = new.compute_shipment_panel_aggregates(*args)

    assert in_order(answer) == in_order(old.compute_shipment_panel_aggregates(*args))
    assert answer["assigned_workers_by_date"] == {"2031-05-06": ["나래"]}


def test_unreadable_day_is_logged_the_same_way(caplog: pytest.LogCaptureFixture) -> None:
    def _lines(module: Any) -> list[str]:
        caplog.clear()
        with caplog.at_level(logging.DEBUG, logger=module.__name__):
            module.compute_shipment_panel_aggregates([_order(4, days=("날짜아님",))], START, END, WORKERS)
        return [record.getMessage() for record in caplog.records if record.name == module.__name__]

    assert _lines(new) == _lines(old)
    assert len(_lines(new)) == 2


SETTINGS = [
    {"name": "나래", "capacity": 30.26, "off_dates": ["2031-05-03"]},
    {"name": " 가온", "capacity": 25, "off_dates": None},
    {"name": "다솜", "capacity": None},
    {"name": "라온", "capacity": 10, "off_dates": ["2031-05-06"]},
]


@pytest.mark.parametrize("extra", [(), (None, None), ({"2031-05-06": 3}, {"2031-05-07": 2})])
@pytest.mark.parametrize("settings", [[], SETTINGS])
def test_payloads_same_as_old(settings: list, extra: tuple) -> None:
    args = (START, END, {"2031-05-05"}, {"2031-05-06": 4}, "2031-05-06", settings,
            {"2031-05-06": ["가온", "나래"], "2031-05-03": ["나래"]},
            {"2031-05-06": 15.26, "2031-05-07": 25.31, "2031-05-08": 500.0}, *extra)
    answer = new.compute_shipment_derived_template_payloads(*args)

    assert in_order(answer) == in_order(old.compute_shipment_derived_template_payloads(*args))
    assert len(answer["construction_panel_dates"]) == len(answer["remaining_panel_dates"]) == 14


def test_payload_alerts_turn_on_at_the_limit() -> None:
    def _day(capacity: float, people: int) -> dict:
        crew = [{"name": f"사람{n}", "capacity": capacity if n == 0 else 0} for n in range(people)]
        args = (START, START, set(), {}, "", crew, {}, {})
        answer = new.compute_shipment_derived_template_payloads(*args)
        assert in_order(answer) == in_order(old.compute_shipment_derived_template_payloads(*args))
        return answer["remaining_panel_dates"][0]

    assert _day(40, 3)["alert_capacity"] is True and _day(40.1, 3)["alert_capacity"] is False
    assert _day(40, 3)["alert_workers"] is True and _day(40, 4)["alert_workers"] is False
