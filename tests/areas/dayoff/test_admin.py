"""출고팀이 쉬는 날 신청을 처리하는 주소: 새 코드가 옛 코드와 똑같이 답하고 똑같이 적는다."""

from __future__ import annotations

import json

import pytest

from db import db_session
from foms.api.shipment import dayoff as old_view
from foms.areas.dayoff.routes import admin as new_view
from foms.services.erp_shipment_settings import DEFAULT_ERP_WORKER_CAPACITY, ERP_SHIPMENT_SETTINGS_KEY
from foms.services.notifications import installer_notices
from models import SystemSetting
from tests.areas.dayoff.seeds import (
    DECIDE,
    ME,
    MINE,
    MY_OFF,
    OTHER,
    SHIPPER,
    add_request,
    add_settings,
    add_work,
)
from tests.areas.shipment.switch_pair import Call, Person


def _approve(number: int, who=SHIPPER) -> Call:
    return Call(who, "POST", f"{DECIDE}/{number}/approve")


def _reject(number: int, reason=None, who=SHIPPER) -> Call:
    return Call(who, "POST", f"{DECIDE}/{number}/reject", {"reason": reason})


def _list(query: str = "", who=SHIPPER) -> Call:
    return Call(who, "GET", DECIDE + query)


def _statuses(answers) -> list[int]:
    return [status for status, _text in answers]


def _waiting() -> None:
    """신청 1 · 2 는 기다리는 것, 3 은 받아 준 것, 4 는 거절한 것, 5 는 취소한 것, 6 은 설정에서 사라진 이름, 7 은 하나 더 기다리는 것."""
    add_settings()
    add_work()
    add_request(1, ["2026-12-24", "2026-12-23", MY_OFF], memo="가짜 까닭")
    add_request(1, ["2026-12-28"], name=OTHER.name)
    add_request(1, ["2026-12-29"], status="APPROVED")
    add_request(1, ["2026-12-30"], status="REJECTED", reason="가짜 거절")
    add_request(1, ["2026-12-31"], status="CANCELED")
    add_request(1, ["2027-01-02"], name="가짜떠난이")
    add_request(1, ["2027-01-03"])


@pytest.mark.parametrize("query", ["", "?status=all", "?status=ALL", "?status=WAITING", "?status=모름", "?status= ALL "])
def test_목록(pair, query) -> None:
    (status, text), = pair(_waiting, [_list(query)])
    data = json.loads(text)["data"]
    assert status == 200
    assert data["waiting_count"] == 4
    assert len(data["requests"]) == (7 if "ALL" in query.upper() else 4)


def test_신청이_없어도_목록은_열린다(pair) -> None:
    assert _statuses(pair(add_settings, [_list()])) == [200]


@pytest.mark.parametrize("who, status", [
    (None, None),
    (ME, 403),
    (Person("가짜시공장", role="MANAGER", team="CONSTRUCTION"), 403),
    (Person("가짜시공장", role="manager", team="CONSTRUCTION"), None),
    (Person("가짜직책없음", role=""), None),
    (Person("가짜출고장", role="MANAGER"), 200),
    (Person("가짜관리", role="ADMIN", team=None), 200),
    (Person("가짜영업", team="SALES"), 403),
    (Person("가짜영업장", role="MANAGER", team="SALES"), None),
    (Person("가짜구경", role="VIEWER"), 403),
    (Person("가짜그만둠", active=False), None),
])
def test_권한(pair, who, status) -> None:
    def seed() -> None:
        add_settings()
        add_request(1, ["2026-12-24"])
        add_request(1, ["2026-12-25"])

    answers = pair(seed, [_list(who=who), _approve(1, who), _reject(2, "가짜 거절", who)])
    if status:
        assert _statuses(answers) == [status] * 3


def test_받아_주면_설정에_쉬는_날이_더해진다(pair) -> None:
    answers = pair(_waiting, [_approve(1), _approve(1), _approve(2), _approve(3), _list(), Call(ME, "GET", MINE)])
    assert _statuses(answers) == [200] * 6
    assert [json.loads(text)["data"]["replayed"] for _status, text in answers[:4]] == [False, True, False, True]
    db_session.expire_all()
    setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()
    mine = setting.setting_value["construction_workers"][0]
    assert setting.version == 5
    assert mine["off_dates"] == ["2026-12-23", "2026-12-24", MY_OFF]


def test_받아_줄_수_없는_신청(pair) -> None:
    assert _statuses(pair(_waiting, [_approve(4), _approve(5), _approve(6), _approve(99)])) == [409, 409, 409, 404]


def test_설정이_없으면_받아_주지_못한다(pair) -> None:
    assert _statuses(pair(lambda: add_request(1, ["2026-12-24"]), [_approve(1)])) == [409]


@pytest.mark.parametrize("value", [None, "글자", ["글자"], {}])
def test_설정_모양이_이상하면_받아_주지_못한다(pair, value) -> None:
    def seed() -> None:
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value, version=1))
        add_request(1, ["2026-12-24"])

    assert _statuses(pair(seed, [_approve(1)])) == [409]


def test_쉬는_날_칸이_빈_기사님도_받아_준다(pair) -> None:
    def seed() -> None:
        value = {"construction_workers": ["글자", {"name": OTHER.name}, {"name": f" {ME.name} ", "off_dates": None}]}
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value, version=1))
        add_request(1, ["2026-12-24"])

    assert _statuses(pair(seed, [_approve(1)])) == [200]


def test_이름만_적힌_옛_설정은_칸을_펼쳐_쉬는_날을_넣는다(pair) -> None:
    def seed() -> None:
        value = {"construction_workers": [OTHER.name, f" {ME.name} "]}
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value, version=1))
        add_request(1, ["2026-12-25", "2026-12-24"])

    assert _statuses(pair(seed, [_approve(1)])) == [200]
    db_session.expire_all()
    setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()
    entry = setting.setting_value["construction_workers"][1]
    assert (entry["name"], entry["capacity"], entry["off_dates"]) == (
        ME.name, DEFAULT_ERP_WORKER_CAPACITY, ["2026-12-24", "2026-12-25"])


@pytest.mark.parametrize("reason, status", [("가짜 거절", 200), (" 가짜 거절 ", 200), ("", 400), ("  ", 400), (None, 400),
                                            ("가" * 500, 200), ("가" * 501, 400)])
def test_거절에는_까닭이_있어야_한다(pair, reason, status) -> None:
    assert _statuses(pair(_waiting, [_reject(1, reason), _list("?status=ALL")])) == [status, 200]


def test_거절할_수_없는_신청(pair) -> None:
    answers = pair(_waiting, [_reject(n, "가짜 거절") for n in (3, 4, 5, 99)] + [Call(SHIPPER, "POST", f"{DECIDE}/1/reject")])
    assert _statuses(answers) == [409, 200, 409, 404, 400]


@pytest.mark.parametrize("name, call", [("approve_request", _approve(1)), ("reject_request", _reject(1, "가짜 거절"))])
def test_처리하다_탈이_나면_되돌리고_500(pair, monkeypatch, name, call) -> None:
    def broken(db, **_kwargs):
        raise RuntimeError("가짜 탈")

    for module in (old_view, new_view):
        monkeypatch.setattr(module, name, broken)
    assert _statuses(pair(_waiting, [call])) == [500]


def test_알림과_캐시가_탈나도_처리는_남는다(pair, monkeypatch) -> None:
    def broken(*_args, **_kwargs):
        raise RuntimeError("가짜 탈")

    monkeypatch.setattr(installer_notices, "notify_dayoff_decided", broken)
    for module in (old_view, new_view):
        monkeypatch.setattr(module, "invalidate_dashboard_families", broken)
    assert _statuses(pair(_waiting, [_approve(1), _reject(2, "가짜 거절")])) == [200, 200]
