"""하루치 출고표 — 옛 함수와 새 함수에 같은 줄을 넣어 묶음 · 이름판 · 합계를 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.ship_assign.service.separate_install import SeparateView
from foms.areas.ship_board.service.day_sheet import build_tablet_day_sheet
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet as old_day_sheet
from tests.areas.ship_board import in_order

DAY = "2031-05-06"
SETTINGS = [
    {"name": " 나래 ", "capacity": 10, "off_dates": [DAY]},
    {"name": "외주", "capacity": None, "off_dates": None},
    {"name": "가온", "capacity": 5, "off_dates": ["2031-05-07"]},
    {"name": "나래", "capacity": 99, "off_dates": []},
    {"name": "", "capacity": 3},
    None,
    {"name": "Tom", "capacity": 0},
]
TECHNICIANS = ["다솜", " 가온 ", "", None, "다솜", "하람", "TINA"]
SEPARATE = [
    {"name": "바다지사", "kind": "partner"},
    {"name": "행거집", "kind": "outsource"},
    {"name": "하람", "kind": "outsource"},
    {"name": "종류없음", "kind": ""},
    "꼴이 틀린 값",
]


def _row(oid: int, workers: list[str], units: float = 4.0, *, items: int = 1, view: SeparateView | None = None,
         **marks: Any) -> SimpleNamespace:
    """출고 줄 하나. ``units`` 는 품목 하나의 자수다."""
    goods = [{"product_name": f"장{n}", "spec_width": str(int(units * 300)), "uid": f"u{oid}-{n}"} for n in range(items)]
    return SimpleNamespace(
        id=oid, status="CONSTRUCTION", is_erp_order=True, is_regional=False,
        structured_data={"shipment": {"construction_workers": workers}, "items": goods},
        shipment_visible_items=goods, shipment_separate=view, **marks)


def _as_row(oid: int, workers: list[str], units: float = 4.0, **marks: Any) -> SimpleNamespace:
    return _row(oid, workers, units, schedule_row_is_as=True, **marks)


def _plain_rows() -> list[SimpleNamespace]:
    return [
        _row(1, ["하늘", "가온"], 6),
        _as_row(2, []),
        _as_row(3, ["나래"]),
        _row(4, ["나래", " 나래", ""], 11),
        _row(5, []),
        _row(6, ["가온"], 7, schedule_as_visit_too=True),
        _as_row(7, ["다솜"]),
        _as_row(8, ["가온", "tom"], 3, schedule_as_keeps_units=True),
        _row(9, ["바다지사"]),
        _row(10, ["라온"], 0),
        _as_row(11, []),
        _row(12, ["Tom"], 0.1, items=3),
    ]


def _judged_rows() -> list[SimpleNamespace]:
    """별도 시공 판정이 붙은 줄 — 우리 · 같이 든 주문 · 별도 · 빈 품목이 있는 줄 · AS."""
    return [
        _row(21, ["나래"], view=SeparateView(names=("나래",), our_names=("나래",), item_names=(("나래",),),
                                          shares=(("나래", 4.0),))),
        _row(22, ["가온", "행거집"], items=2, view=SeparateView(
            names=("행거집", "가온"), our_names=("가온",), separate_names=("행거집",), separate_units=4.0,
            item_names=(("행거집",), ("가온",)), shares=(("가온", 4.0),), split=True)),
        _row(23, ["바다지사"], 3.33333, view=SeparateView(
            counted=False, separate=True, kinds=("partner",), separate_names=("바다지사",), names=("바다지사",),
            item_names=(("바다지사",),))),
        _row(24, ["가온", "나래"], items=3, view=SeparateView(
            names=("가온", "나래"), our_names=("가온", "나래"), item_names=(("가온",), (), ("나래",)),
            shares=(("가온", 4.0), ("나래", 4.0)), split=True, empty_items=1)),
        _row(25, [], view=SeparateView(names=(), item_names=((),), empty_items=1)),
        _as_row(26, ["하람", "가온"], view=SeparateView(names=("하람", "가온"), separate_names=("하람",),
                                                    item_names=(("하람", "가온"),), empty_items=1)),
        _row(32, ["나래"], items=2, view=SeparateView(names=("나래",), our_names=("나래",), item_names=(("나래",), ()),
                                                   shares=(("나래", 4.0),), empty_items=1)),
        _as_row(27, [], view=SeparateView(names=())),
        _row(28, ["가온"], view=None),
        _row(29, ["행거집", "나래"], view=SeparateView(separate_names=("행거집",), separate_units=1.0)),
        _row(30, ["지방"], 2.5, view=SeparateView(counted=False, separate=True, kinds=("load",), names=("지방",),
                                               item_names=(("지방",),), empty_items=2)),
        _as_row(31, ["나래"], schedule_as_keeps_units=True, view=SeparateView(counted=False, separate=True, names=("나래",))),
    ]


def _both(rows: Any, **words: Any) -> dict:
    """옛 함수와 새 함수의 답이 열쇠 차례까지 같은지 보고 새 답을 돌려준다."""
    call = {"worker_settings": SETTINGS, "target_date": DAY, **words}
    new = build_tablet_day_sheet(rows, **call)
    assert in_order(new) == in_order(old_day_sheet(rows, **call))
    return new


@pytest.mark.parametrize("rows", [_plain_rows(), _judged_rows(), _plain_rows() + _judged_rows(), _judged_rows()[::-1], [], None])
@pytest.mark.parametrize("words", [
    {},
    {"target_date": None},
    {"worker_settings": None},
    {"as_technicians": TECHNICIANS},
    {"separate_installers": SEPARATE},
    {"separate": True},
    {"separate": True, "separate_installers": SEPARATE},
    {"separate": True, "separate_installers": SEPARATE, "as_technicians": TECHNICIANS},
    {"separate": True, "separate_installers": SEPARATE, "as_technicians": TECHNICIANS, "worker_settings": []},
])
def test_same_as_old(rows: Any, words: dict[str, Any]) -> None:
    _both(rows, **words)


def test_groups_stand_in_screen_order() -> None:
    sheet = _both(_plain_rows())

    assert [(g["key"], g["as_unassigned"], [r["order"].id for r in g["rows"]]) for g in sheet["groups"]] == [
        ("", False, [5]), ("나래", False, [4, 3]), ("가온", False, [6, 8]), ("tom", False, [12]), ("다솜", False, [7]),
        ("라온", False, [10]), ("바다지사", False, [9]), ("하늘", False, [1]), ("", True, [2, 11])]
    assert [r["no"] for g in sheet["groups"] for r in g["rows"]] == list(range(1, 13))


def test_colors_run_past_ten_people() -> None:
    sheet = _both([_row(n, [f"사람{n:02d}", f"짝{n:02d}"]) for n in range(1, 8)])

    assert [p["color_index"] for p in sheet["people"] if p["name"].startswith("사람")] == [1, 2, 3, 4, 5, 6, 7]
    assert [p["color_index"] for p in sheet["people"] if p["name"].startswith("짝")] == [8, 9, 10, 1, 2, 3, 4]


def test_people_board_marks_each_kind_of_person() -> None:
    people = {p["name"]: p for p in _both(
        _judged_rows(), separate=True, separate_installers=SEPARATE, as_technicians=TECHNICIANS)["people"]}

    assert people["나래"]["off"] is True and people["가온"]["off"] is False
    assert people["가온"]["over"] is True and people["외주"]["capacity"] is None
    assert people["다솜"]["as_tech"] is True and "as_tech" not in people["가온"]
    assert people["하람"]["sep"] == "outsource" and people["바다지사"]["units"] == 0


def test_name_in_a_row_wins_over_the_settings_spelling() -> None:
    sheet = _both([_as_row(1, ["tina"])], as_technicians=["TINA"], separate=True,
                  separate_installers=[{"name": "Tina", "kind": "partner"}])

    assert sheet["groups"][0]["key"] == "tina" and [p["name"] for p in sheet["people"]][-1] == "tina"
    technician_first = _both([], as_technicians=["TINA"], separate=True,
                             separate_installers=[{"name": "Tina", "kind": "partner"}])
    assert technician_first["people"][-1]["name"] == "TINA"


def test_names_saved_as_numbers_are_read_as_text() -> None:
    sheet = _both([], worker_settings=[{"name": 7, "capacity": 1}], as_technicians=[8])

    assert [p["name"] for p in sheet["people"]] == ["7", "8"]


def test_period_view_never_marks_a_day_off() -> None:
    people = _both([], worker_settings=[{"name": "나래", "off_dates": [None]}], target_date=None)["people"]

    assert [p["name"] for p in people] == ["나래"] and not any(p["off"] for p in people)


def test_shares_are_rounded_to_four_digits() -> None:
    people = _both([_row(1, ["가온", "나래", "라온"], 4)])["people"]

    assert [p["units"] for p in people if p["count"]] == [1.3333, 1.3333, 1.3333]


def test_separate_group_and_elsewhere_notes() -> None:
    sheet = _both(_judged_rows(), separate=True, separate_installers=SEPARATE)

    last = sheet["groups"][-1]
    assert last["separate"] is True and last["units"] == 5.8 and "elsewhere" not in last
    assert sheet["unassigned_elsewhere"] == [
        {"name": "나래", "count": 1, "separate": False}, {"name": "가온", "count": 1, "separate": False}]
    assert sheet["unassigned_orders"] == sheet["unassigned"] + 2
    marks = {r["order"].id: r["marks"] for g in sheet["groups"] for r in g["rows"]}
    assert marks[22] is True and marks[21] is False
