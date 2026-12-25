"""쉬는 날 화면 자료: 저장 값이 비었거나 차례가 섞였어도 옛 함수와 새 함수가 같은 것을 돌려준다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import JSON

from db import db_session
from foms.areas.dayoff.service import requests as new_code
from foms.services import installer_dayoff as old_code
from models import InstallerDayoffRequest, User
from tests.areas.dayoff.seeds import ME, OTHER, add_work
from tests.areas.ship_assign.seeds import add_order

TODAY = datetime.date(2026, 12, 16)


@pytest.mark.parametrize("counts", [
    {}, {"2026-12": {"approved": 2, "waiting": 1}}, {"2027-01": {"approved": 0, "waiting": 3}},
])
def test_달마다_횟수(counts) -> None:
    several = SimpleNamespace(dates=["2027-02-01", "2026-12-30", datetime.date(2027, 1, 2), "2026-12-31"])
    rows = new_code.month_breakdown(several, counts)
    assert rows == old_code.month_breakdown(several, counts)
    assert [(row["month"], row["this_request"]) for row in rows] == [("2026-12", 2), ("2027-01", 1), ("2027-02", 1)]
    assert rows[-1]["total"] == 0


def test_날짜가_없는_신청은_달도_없다() -> None:
    empty = SimpleNamespace(dates=None)
    assert new_code.month_breakdown(empty, {}) == old_code.month_breakdown(empty, {}) == []


@pytest.fixture()
def people(client) -> dict[str, Any]:
    """기사 둘과 갖가지 상태의 신청."""
    add_work()
    users = {}
    for key, name in (("me", ME.name), ("other", OTHER.name)):
        user = User(username=f"views_{key}", password="x", name=name, role="STAFF", team="CONSTRUCTION")
        db_session.add(user)
        db_session.flush()
        users[key] = user
    for key, name, status, dates in (
        ("me", ME.name, "WAITING", ["2026-12-23", "2026-12-24", "2027-01-05"]),
        ("me", ME.name, "APPROVED", ["2026-12-28"]),
        ("me", ME.name, "REJECTED", ["2026-12-23"]),
        ("me", ME.name, "WAITING", []),
        ("other", OTHER.name, "WAITING", ["2026-12-24", "2027-02-01"]),
        ("other", "목록에 없는 기사", "WAITING", ["2026-12-23"]),
    ):
        db_session.add(InstallerDayoffRequest(user_id=users[key].id, worker_name=name, status=status, dates=dates))
    db_session.commit()
    return users


def _settings(monkeypatch: pytest.MonkeyPatch, off_dates: Any) -> None:
    workers = ["글자", {"name": OTHER.name}, {"name": ME.name, "off_dates": off_dates}]
    for module in (old_code, new_code):
        monkeypatch.setattr(module, "load_erp_shipment_settings", lambda: {"construction_workers": workers})


OFF_DATES = [None, [], ["2026-12-30", "2026-12-26"], [datetime.date(2026, 12, 30), datetime.date(2026, 12, 26)]]


@pytest.mark.parametrize("off_dates", OFF_DATES)
def test_기사_화면_자료(people, monkeypatch, off_dates) -> None:
    _settings(monkeypatch, off_dates)
    view = new_code.worker_view(db_session, people["me"], TODAY)
    assert view == old_code.worker_view(db_session, people["me"], TODAY)
    assert view["today"] == "2026-12-16" and view["work_dates"]
    assert view["off_dates"] == (["2026-12-26", "2026-12-30"] if off_dates else [])


@pytest.mark.parametrize("off_dates", OFF_DATES)
@pytest.mark.parametrize("status", ["WAITING", "ALL"])
def test_출고_담당_목록(people, monkeypatch, status, off_dates) -> None:
    _settings(monkeypatch, off_dates)
    listed = new_code.shipment_list(db_session, status)
    assert listed == old_code.shipment_list(db_session, status)
    assert len(listed["requests"]) == (4 if status == "WAITING" else 6)
    clashes = {(row["worker_name"], clash["date"]): clash["count"] for row in listed["requests"] for clash in row["clashes"]}
    assert clashes[(ME.name, "2026-12-23")] == 2


def test_이달_첫날_시공부터_보여_준다(people, monkeypatch) -> None:
    _settings(monkeypatch, [])
    add_order(days=("2026-11-30",), workers=[ME.name])
    add_order(days=("2026-12-01",), workers=[ME.name])
    seen = new_code.worker_view(db_session, people["me"], TODAY)
    assert seen == old_code.worker_view(db_session, people["me"], TODAY)
    assert "2026-11-30" not in seen["work_dates"]
    assert seen["work_dates"][0] == "2026-12-01"


def test_날짜가_없이_남은_신청도_목록에_나온다(people, monkeypatch) -> None:
    _settings(monkeypatch, [])
    db_session.add(InstallerDayoffRequest(user_id=people["other"].id, worker_name=OTHER.name, status="WAITING", dates=JSON.NULL))
    db_session.commit()
    listed = new_code.shipment_list(db_session)
    assert listed == old_code.shipment_list(db_session)
    assert len(listed["requests"]) == 5


def test_시공자_목록이_아예_없을_때(people, monkeypatch) -> None:
    for module in (old_code, new_code):
        monkeypatch.setattr(module, "load_erp_shipment_settings", lambda: {})
    assert new_code.shipment_list(db_session) == old_code.shipment_list(db_session)


@pytest.mark.parametrize("off_dates", OFF_DATES)
@pytest.mark.parametrize("dates", [["2026-12-30"], ["2026-12-26", "2026-12-31"], ["2027-01-20", "2027-01-21"], ["2027-01-05"]])
def test_신청하기(people, monkeypatch, dates, off_dates) -> None:
    _settings(monkeypatch, off_dates)

    def _ask(module: Any) -> Any:
        try:
            made = module.create_request(db_session, user=people["me"], dates=dates, today=TODAY)
        except (old_code.DayoffError, new_code.DayoffError) as refused:
            return refused.message, refused.status_code
        finally:
            db_session.rollback()
        for changing in ("id", "created_at"):
            made["request"].pop(changing)
        return made

    before, after = _ask(old_code), _ask(new_code)
    assert after == before
    if dates == ["2027-01-05"]:
        assert after[1] == 409


def test_날짜가_빈_옛_신청이_있어도_신청된다(people, monkeypatch) -> None:
    _settings(monkeypatch, None)
    blank = SimpleNamespace(dates=None, status="WAITING", user_id=people["me"].id, worker_name=ME.name)
    for module in (old_code, new_code):
        monkeypatch.setattr(module, "_live_requests", lambda *_args: [blank])
        made = module.create_request(db_session, user=people["me"], dates=["2027-01-20"], today=TODAY)
        db_session.rollback()
        assert (made["month_count"], made["request"]["status"]) == (1, "WAITING")
