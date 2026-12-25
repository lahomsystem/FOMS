"""시공팀 묶음 셈: 옛 함수와 같은 값을 준다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.ship_assign.service.separate_install import SeparateView
from foms.areas.ship_board.service import team_groups
from foms.web.shipment import dashboard as old
from models import Order, OrderScheduleDate
from tests.areas.ship_assign.both_ways import first_differences, run_once
from tests.areas.ship_assign.seeds import (
    DAY,
    OURS,
    OURS_2,
    OUTSOURCE,
    U1,
    U2,
    add_order,
    item,
)

STRANGER = "가짜모르는팀"
TEAMS = [{"name": OURS, "capacity": 40}, {"name": OURS_2, "capacity": None}, {"name": "", "capacity": 9}, {"capacity": 5},
         {"name": " 가짜띄운팀 ", "capacity": "12.5"}]


def _row(workers: list, width: str = "3000", separate: SeparateView | None = None) -> Order:
    """표에 선 줄 하나. 자수는 폭 / 300 이다."""
    row = Order(is_erp_order=True, structured_data={"items": [item(U1, width)], "shipment": {"construction_workers": workers}})
    if separate is not None:
        row.shipment_separate = separate
    return row


ROWS = {
    "두 줄": lambda: [_row([OURS]), _row([OURS, OURS_2], "4500")],
    "빈 이름은 건너뛴다": lambda: [_row(["", None, f" {OURS_2} "])],
    "시공자 없음": lambda: [_row([]), _row([" "], "600")],
    "설정에 없는 팀": lambda: [_row([STRANGER])],
    "정원 넘음": lambda: [_row([OURS], "15000")],
    "띄어 쓴 팀": lambda: [_row(["가짜띄운팀"])],
    "별도 줄은 뺀다": lambda: [_row([OUTSOURCE], separate=SeparateView(counted=False, separate=True)), _row([OURS])],
    "같이 든 줄": lambda: [_row([OUTSOURCE, OURS], separate=SeparateView(our_names=(OURS,), separate_units=4.0))],
    "별도 몫이 더 큰 줄": lambda: [_row([OURS], separate=SeparateView(our_names=(OURS,), separate_units=99.0))],
    "우리 이름 없는 판정": lambda: [_row([OURS_2], separate=SeparateView())],
    "출고 칸이 없는 옛 주문": lambda: [Order(is_erp_order=True, structured_data={"items": [item(U1, "900")]}), _row([OURS])],
    "줄 없음": lambda: [],
}
SHEETS: dict[str, Any] = {
    "없음": None,
    "빈 표": {},
    "사람 몫": {"people": [{"name": OURS, "units": 7.25, "count": 4}, {"name": STRANGER, "units": 1, "count": 1}],
             "groups": [{"key": OURS, "elsewhere": [{"name": OURS_2, "count": 1}]}, {"key": ""}, {"key": OURS_2}]},
    "이름 없는 사람": {"people": [{"name": "", "units": 3, "count": 9}], "groups": None},
    "이름 없는 묶음": {"people": [], "groups": [{"elsewhere": []}, {"key": "", "elsewhere": [{"name": OURS, "count": 1}]}]},
}


@pytest.mark.parametrize("sheet", SHEETS)
@pytest.mark.parametrize("rows", ROWS)
def test_묶음_머리는_옛것과_같다(app, rows, sheet) -> None:
    new = team_groups._compute_shipment_team_group_meta(ROWS[rows](), TEAMS, SHEETS[sheet])
    assert new == old._compute_shipment_team_group_meta(ROWS[rows](), TEAMS, SHEETS[sheet])


def test_묶음_머리의_값(app) -> None:
    meta = team_groups._compute_shipment_team_group_meta([*ROWS["두 줄"](), _row([STRANGER])], TEAMS)
    assert meta[OURS] == {"units": "25.0", "count": 2, "capacity": "40.0", "remaining": "15.0", "other": ""}
    assert (meta[STRANGER]["capacity"], meta[STRANGER]["remaining"]) == (None, None)


def test_사람_몫이_있으면_그것을_쓰고_다른_묶음을_알린다(app) -> None:
    head = team_groups._compute_shipment_team_group_meta(ROWS["두 줄"](), TEAMS, SHEETS["사람 몫"])[OURS]
    assert (head["units"], head["count"], head["remaining"]) == ("7.2", 4, "32.8")
    assert OURS_2 in head["other"]


def _day_orders() -> None:
    add_order(workers=[OURS])
    add_order(workers=[OURS, OURS, STRANGER, ""], items=[item(U1, "3000"), {**item(U2, "900"), "construction_date": "2026-12-20"}])
    add_order(workers=[])
    add_order(workers=[OURS_2], days=("2026-12-18",))
    deleted = db_session.get(Order, add_order(workers=[OURS]))
    deleted.deleted_at = "2026-12-10 00:00:00"
    visit = add_order(workers=[OURS_2], days=())
    db_session.add(OrderScheduleDate(order_id=visit, kind="as_visit", date=DAY, source="test"))
    db_session.commit()


def _odd_orders() -> None:
    """출고 칸이 비었거나 AS 를 받아 지금 시공자가 바뀐 주문."""
    plan = {"items": [item(U1, "3000")], "schedule": {"construction": {"date": DAY}}}
    add_order(document=plan)
    add_order(document={**plan, "shipment": {"construction_workers": None}})
    add_order(workers=[OURS_2], main_installers=[OURS])


@pytest.mark.parametrize("orders", [_day_orders, _odd_orders])
@pytest.mark.parametrize("day", [DAY, "2026-12-18", "2026-12-25", None, ""])
def test_남은_자수는_옛것과_같은_쿼리로_같은_값을_낸다(app, monkeypatch, day, orders) -> None:
    old_left, old_log = run_once(monkeypatch, orders,
                                 lambda _: old.compute_team_remaining_units_for_date(db_session, day, TEAMS))
    new_left, new_log = run_once(monkeypatch, orders,
                                 lambda _: team_groups.compute_team_remaining_units_for_date(db_session, day, TEAMS))
    assert first_differences(old_log, new_log) == []
    assert new_left == old_left


def test_남은_자수는_시공자_수로_나눠_뺀다(app, monkeypatch) -> None:
    left, _log = run_once(monkeypatch, _day_orders,
                          lambda _: team_groups.compute_team_remaining_units_for_date(db_session, DAY, TEAMS))
    assert left[OURS] == pytest.approx(40 - 7860 / 300 - 10 / 2)
    assert left[OURS_2] == 0
