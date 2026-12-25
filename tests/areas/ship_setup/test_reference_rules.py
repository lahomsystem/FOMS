"""출고 설정 명단을 검사하고 다듬는 규칙: 새 코드가 옛 코드와 같은 값과 같은 거절 글을 낸다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.areas.ship_setup.schemas import reference as new_errors
from foms.areas.ship_setup.service import reference_rules as new_rules
from foms.services import shipment_reference as old_rules
from tests.areas.ship_setup.seeds import SAVED


def _outcome(rules: Any, error: type[Exception], call: str, *args: Any) -> tuple:
    try:
        return "값", getattr(rules, call)(*args)
    except error as refused:
        return type(refused).__name__, str(refused), refused.status_code, refused.error_code


def _same(call: str, *args: Any, new_name: str = "") -> tuple:
    """옛 함수와 새 함수의 끝이 같은지 보고 그 끝을 준다. 이름이 바뀐 함수는 ``new_name`` 에 새 이름을 준다."""
    old = _outcome(old_rules, old_rules.ShipmentReferenceError, call, *args)
    new = _outcome(new_rules, new_errors.ShipmentReferenceError, new_name or call, *args)
    assert new == old
    return new


def _names(count: int) -> list[str]:
    return [f"가짜{number}" for number in range(count)]


def _people(count: int, **more: Any) -> list[dict[str, Any]]:
    return [{"name": name, **more} for name in _names(count)]


FULL = {
    "construction_time": [" 오전 ", "", "오후", {"text": "종일"}, {}],
    "drawing_managers": ["가짜갑", {"name": " 가짜을 ", "name_en": "Eul", "phone": " 000 "}, {"english_name": "No"}],
    "measurement_managers": ["가짜병", {"name": "가짜정", "phone": "1", "sort_order": "7"}, {"name": ""}, None],
    "site_extra": [{"text": "사다리차"}, 3],
    "construction_workers": [
        "가짜기사갑 12", {"name": "가짜기사을", "capacity": "30", "off_dates": [" 2026-12-27", "2026-12-27", "", None]},
        {"name": "가짜기사병", "capacity": -1, "phone": " 000 "}, {"name": "가짜기사을", "capacity": 1}, {"name": " "},
        {"name": "가짜기사정", "capacity": 0, "off_dates": "2026-12-27"}, {"name": "가짜기사무", "capacity": "많이"},
    ],
    "as_technicians": ["가짜수리", " "],
    "orderer_options": ["가짜발주"],
    "separate_installers": [{"name": " 가짜협력 ", "kind": "partner"}, {"name": "", "kind": "없음"},
                            {"name": "가짜외주", "kind": "outsource"}],
}


def test_다듬은_값() -> None:
    kind, value = _same("validate_reference_payload", FULL)
    assert kind == "값"
    assert value["construction_time"] == ["오전", "오후", "종일"]
    assert [worker["capacity"] for worker in value["construction_workers"]][1:] == [30, 10, 0, 10]
    assert value["construction_workers"][1]["off_dates"] == ["2026-12-27"]


def test_보내지_않은_목록은_결과에_없다() -> None:
    _kind, value = _same("validate_reference_payload", {})
    assert set(value) == {"construction_time", "drawing_managers", "measurement_managers", "site_extra"}


@pytest.mark.parametrize("payload", [None, [], "글자", 3, {"모름": 1, "가": 2, "나": 3, "다": 4}, {"drawing_manager": []}])
def test_몸이_이상하면_400(payload) -> None:
    assert _same("validate_reference_payload", payload)[2] == 400


@pytest.mark.parametrize("field", sorted(FULL))
@pytest.mark.parametrize("value", [None, "글자", {"a": 1}])
def test_목록이_아니면_400(field, value) -> None:
    assert _same("validate_reference_payload", {field: value})[2] == 400


@pytest.mark.parametrize(("field", "most"), [
    ("construction_time", 50), ("drawing_managers", 100), ("measurement_managers", 100), ("site_extra", 100),
    ("construction_workers", 100), ("as_technicians", 100), ("orderer_options", 50), ("separate_installers", 50),
])
def test_개수_한도(field, most) -> None:
    # 시공자 이름은 끝의 숫자를 떼므로 서로 다른 이름이 되게 글자로 센다.
    make = _people if field.endswith(("managers", "installers")) else lambda count, **_: _names(count)
    more = {"kind": "partner"} if field == "separate_installers" else {}
    assert _same("validate_reference_payload", {field: make(most, **more)})[0] == "값"
    assert _same("validate_reference_payload", {field: make(most + 1, **more)})[2] == 400


@pytest.mark.parametrize(("field", "column", "most"), [
    ("construction_time", None, 50), ("site_extra", None, 500), ("as_technicians", None, 200),
    ("orderer_options", None, 40), ("construction_workers", "name", 200), ("construction_workers", "phone", 50),
    ("drawing_managers", "name", 100), ("drawing_managers", "english_name", 100), ("drawing_managers", "phone", 50),
    ("measurement_managers", "name", 100), ("measurement_managers", "phone", 50), ("separate_installers", "name", 200),
])
def test_글자_수_한도(field, column, most) -> None:
    def body(length: int) -> dict[str, Any]:
        text = "가" * length
        row: Any = {"name": "가짜", "kind": "partner", column: text} if column else text
        return {field: [row]}

    assert _same("validate_reference_payload", body(most))[0] == "값"
    assert _same("validate_reference_payload", body(most + 1))[2] == 400


@pytest.mark.parametrize(("field", "rows"), [
    ("construction_time", ["오전", " 오전"]), ("site_extra", ["가", {"text": "가"}]),
    ("drawing_managers", ["가짜", {"name": "가짜 "}]), ("measurement_managers", ["가짜", {"name": "가짜"}]),
    ("separate_installers", [{"name": "Fake", "kind": "partner"}, {"name": "fake ", "kind": "outsource"}]),
])
def test_같은_것이_두_번이면_422(field, rows) -> None:
    assert _same("validate_reference_payload", {field: rows})[2] == 422


@pytest.mark.parametrize("row", ["글자", None, {"name": "가짜"}, {"name": "가짜", "kind": ""}, {"name": "가짜", "kind": "모름"}])
def test_별도_시공_줄이_이상하면_400(row) -> None:
    assert _same("validate_reference_payload", {"separate_installers": [row]})[2] == 400


@pytest.mark.parametrize(("order", "expected"), [
    (None, 999), ("", 999), (0, 0), ("9999", 9999), (2.9, 2), (-1, None), (10000, None), ("첫째", None), ([], None),
])
def test_차례_번호(order, expected) -> None:
    outcome = _same("validate_reference_payload", {"measurement_managers": [{"name": "가짜", "sort_order": order}]})
    assert (outcome[1]["measurement_managers"][0]["sort_order"] if outcome[0] == "값" else None) == expected


@pytest.mark.parametrize("raw", [
    None, "글자", {}, ["가짜갑", " ", "가짜갑", 3, None],
    [{"name": 7, "english_name": 8, "phone": 9}],
    [{"name": "가짜갑", "english_name": "A"}, {"name": "가짜갑", "english_name": "B"}, {"name": None}, {"name_en": "C"},
     {"name": "가짜을", "name_en": " E ", "phone": " 1 "}],
])
def test_도면_담당_다듬기(raw) -> None:
    assert _same("normalize_drawing_managers", raw)[0] == "값"


@pytest.mark.parametrize(("names", "english"), [
    (None, None), (["가짜갑", " 가짜을 ", ""], {"가짜갑": " A ", "가짜병": "C", " ": "D", "가짜을": None}),
    ("글자", {"가짜갑": "A"}), (["가짜갑"], ["글자"]), ([7, "  ", "가짜갑"], {" 가짜병 ": " C ", 8: "D", "가짜갑": 9}),
])
def test_옛_도면_담당_두_칸을_합친다(names, english) -> None:
    assert _same("backfill_drawing_managers_from_legacy", names, english)[0] == "값"


@pytest.mark.parametrize("raw", [
    None, "글자", {}, SAVED, FULL,
    {"drawing_manager": ["가짜갑"], "drawing_manager_en": {"가짜갑": "A"}, "measurement_manager": ["가짜병"]},
    {"drawing_managers": [], "drawing_manager": ["가짜갑"], "measurement_managers": []},
    {"measurement_manager": [{"name": "가짜병", "phone": "1"}], "site_extra": None},
])
def test_옛_화면이_읽는_모양으로_바꾼다(raw) -> None:
    assert _same("project_to_legacy_shape", raw)[0] == "값"


@pytest.mark.parametrize(("stored", "canonical", "clash"), [
    (SAVED, {}, False), (SAVED, {"construction_time": []}, False), (None, {"construction_workers": []}, False),
    (SAVED, {"construction_workers": [{"name": " 가짜협력"}]}, True),
    (SAVED, {"separate_installers": [{"name": "가짜기사갑", "kind": "partner"}]}, True),
    (SAVED, {"construction_workers": [{"name": "가짜협력"}], "separate_installers": []}, False),
    ({"construction_workers": ["FAKE"]}, {"separate_installers": [{"name": "fake", "kind": "partner"}]}, True),
    ("글자", {"separate_installers": [{"name": "가짜기사갑", "kind": "partner"}]}, False),
])
def test_시공자와_별도_시공이_겹치는지(stored, canonical, clash) -> None:
    outcome = _same("_check_separate_overlap", stored, canonical, new_name="check_separate_overlap")
    assert (outcome[0] != "값") == clash
