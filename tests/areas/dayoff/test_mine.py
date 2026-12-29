"""시공자가 쉬는 날을 신청하고 취소하는 주소: 새 코드가 옛 코드와 똑같이 답하고 똑같이 적는다."""

from __future__ import annotations

import json

import pytest

from foms.api.construction import dayoff as old_view
from foms.areas.dayoff.routes import mine as new_view
from tests.areas.dayoff.seeds import (
    ME,
    MINE,
    MY_OFF,
    OTHER,
    SHIPPER,
    STRANGER,
    add_request,
    add_settings,
    add_work,
)
from tests.areas.shipment.switch_pair import Call, Person


def _ask(dates, memo=None, who=ME) -> Call:
    return Call(who, "POST", MINE, {"dates": dates, "memo": memo})


def _cancel(number: int, who=ME) -> Call:
    return Call(who, "POST", f"{MINE}/{number}/cancel")


def _statuses(answers) -> list[int]:
    return [status for status, _text in answers]


def _history() -> None:
    add_settings()
    add_work()
    add_request(1, ["2026-12-23", "2026-12-24"], memo="가짜 까닭")
    add_request(1, ["2026-12-28"], status="APPROVED")
    add_request(1, ["2026-12-30"], status="REJECTED", reason="가짜 거절")
    add_request(1, ["2026-12-31"], status="CANCELED")
    add_request(2, ["2027-01-10"], name=OTHER.name)


def test_내_화면은_일정과_신청을_함께_보여_준다(pair) -> None:
    answers = pair(_history, [Call(ME, "GET", MINE), Call(OTHER, "GET", MINE)])
    assert _statuses(answers) == [200, 200]
    data = json.loads(answers[0][1])["data"]
    assert "2026-12-28" in data["work_dates"]
    assert "가짜 거절" in [row["reject_reason"] for row in data["requests"]]


@pytest.mark.parametrize("who, status", [
    (STRANGER, 400),
    (SHIPPER, 403),
    (Person("가짜관리", role="ADMIN", team=None), 403),
    (Person("가짜시공장", role="MANAGER", team="CONSTRUCTION"), 400),
    (Person("가짜그만둠", team="CONSTRUCTION", active=False), None),
    (None, None),
])
def test_시공팀이_아니거나_이름이_없으면_못_쓴다(pair, who, status) -> None:
    answers = pair(add_settings, [Call(who, "GET", MINE), _ask(["2026-12-25"], who=who), _cancel(1, who=who)])
    if status:
        assert _statuses(answers)[:2] == [status, status]
    else:
        assert 200 not in _statuses(answers) and 201 not in _statuses(answers)


@pytest.mark.parametrize("dates, memo, status", [
    (["2026-12-23"], "가짜 글", 201),
    (["2026-12-24", "2026-12-23", "2026-12-24"], "  ", 201),
    (["2026-12-22"], None, 400),
    (["2027-12-17"], None, 201),
    (["2027-12-18"], None, 400),
    ([f"2027-01-{day:02d}" for day in range(6, 32)] + [f"2027-02-{day:02d}" for day in range(1, 6)], None, 201),
    ([f"2027-01-{day:02d}" for day in range(6, 32)] + [f"2027-02-{day:02d}" for day in range(1, 7)], None, 400),
    ([], None, 400),
    (None, None, 400),
    ("2026-12-25", None, 400),
    (["날짜아님"], None, 400),
    ([20261225], None, 201),
    (["2026-12-25"], "가" * 500, 201),
    (["2026-12-25"], "가" * 501, 400),
    (["2026-12-25"], 7, None),
    ([MY_OFF], None, 409),
])
def test_신청(pair, dates, memo, status) -> None:
    answers = pair(add_settings, [_ask(dates, memo), Call(ME, "GET", MINE)])
    if status:
        assert _statuses(answers) == [status, 200]


def test_몸이_없는_신청(pair) -> None:
    assert _statuses(pair(add_settings, [Call(ME, "POST", MINE)])) == [400]


def test_기다리거나_받아_준_날만_겹친다고_한다(pair) -> None:
    days = ["2026-12-23", "2026-12-28", "2026-12-30", "2026-12-31", "2027-01-10"]
    assert _statuses(pair(_history, [_ask([day]) for day in days])) == [409, 409, 201, 201, 201]


def test_여러_날이_겹치면_모두_알려_준다(pair) -> None:
    (status, text), = pair(_history, [_ask(["2026-12-24", MY_OFF, "2026-12-23", "2027-01-20"])])
    assert status == 409
    error = json.loads(text)["error"]
    assert all(day in error for day in ("12월 23일", "12월 24일", "12월 27일")) and "1월 20일" not in error


def test_이름이_같은_다른_계정의_신청도_겹친_것으로_본다(pair) -> None:
    def seed() -> None:
        add_settings()
        add_request(2, ["2026-12-25"])
        add_request(1, ["2026-12-26"], name="가짜옛이름")

    assert _statuses(pair(seed, [_ask(["2026-12-25"]), _ask(["2026-12-26"]), Call(OTHER, "GET", MINE)])) == [409, 409, 200]


def test_한_달에_네_번째_날부터_알려_준다(pair) -> None:
    answers = pair(add_settings, [_ask(["2027-01-06", "2027-01-07", "2027-01-08"]), _ask(["2027-01-09"]),
                                  _ask(["2027-01-10", "2027-02-01"]), Call(ME, "GET", MINE)])
    warnings = [json.loads(text)["data"]["warning"] for _status, text in answers[:3]]
    assert not warnings[0] and warnings[1] and warnings[2]


def test_취소(pair) -> None:
    answers = pair(_history, [_cancel(1), _cancel(1), _cancel(2), _cancel(3), _cancel(4), _cancel(5), _cancel(99),
                              _cancel(5, OTHER)])
    assert _statuses(answers) == [200, 200, 200, 409, 200, 403, 404, 200]
    assert [json.loads(answers[n][1])["data"]["replayed"] for n in (0, 1, 4)] == [False, True, True]


def test_받은_휴무를_취소하면_출고_설정에서도_빠진다(pair) -> None:
    def seed() -> None:
        add_settings()
        add_request(1, ["2026-12-15", MY_OFF], status="APPROVED")
        add_request(1, ["2026-12-01"], status="APPROVED")

    answers = pair(seed, [_cancel(1), _cancel(1), _cancel(2), Call(ME, "GET", MINE)])
    assert _statuses(answers) == [200, 409, 409, 200]
    assert json.loads(answers[0][1])["data"]["request"]["dates"] == ["2026-12-15"]
    assert json.loads(answers[3][1])["data"]["off_dates"] == []


@pytest.mark.parametrize("name, call", [("create_request", _ask(["2026-12-25"])), ("cancel_request", _cancel(1))])
def test_저장하다_탈이_나면_되돌리고_500(pair, monkeypatch, name, call) -> None:
    def broken(db, **_kwargs):
        add_request(1, ["2027-03-01"])
        raise RuntimeError("가짜 탈")

    for module in (old_view, new_view):
        monkeypatch.setattr(module, name, broken)
    assert _statuses(pair(_history, [call])) == [500]


def test_신청이_이백_건을_넘으면_새것부터_이백_건만_보여_준다(pair) -> None:
    def seed() -> None:
        add_settings()
        for number in range(202):
            add_request(1, ["2026-12-30"], status="CANCELED", memo=f"{number}번")

    answers = pair(seed, [Call(ME, "GET", MINE), Call(SHIPPER, "GET", "/api/shipment/dayoff?status=ALL")])
    for _status, text in answers:
        rows = json.loads(text)["data"]["requests"]
        assert (len(rows), rows[0]["memo"], rows[-1]["memo"]) == (200, "201번", "2번")
