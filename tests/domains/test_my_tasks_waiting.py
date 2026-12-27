"""영업 '내 할 일'의 도면팀 작업 중 — 도면이 오기를 기다리는 주문."""

from __future__ import annotations

import datetime
from typing import Any

import pytest

from db import db_session
from foms.areas.my_tasks.schemas import Waiting
from foms.areas.my_tasks.service.gather import gather
from foms.areas.my_tasks.service.waiting import waiting
from models import Order, User
from tests.support.my_tasks_orders import NOW, arrived, as_round, make_seller, opened_as, put_order, utc, utc_text


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _rows(user: User, now: datetime.datetime = NOW) -> list[Waiting]:
    db_session.expire_all()
    return waiting(gather(db_session, user, now))


def _days(user: User) -> dict[int, int | None]:
    return {row["id"]: row["days"] for row in _rows(user)}


def _put_as(owner: User, *rounds: dict[str, Any], stage: str = "COMPLETED", state: str = "RECEIVED", **more: Any) -> int:
    return put_order(owner, stage, columns={"status": f"AS_{state}"}, **{**opened_as(*rounds, state=state), **more})


def _server_text(moment: str) -> str:
    """도면 확인 시각은 서버 시간대로 적힌다. 시험을 돌리는 컴퓨터의 시간대에 맞춘다."""
    return utc(moment).replace(tzinfo=datetime.UTC).astimezone().replace(tzinfo=None).isoformat()


def _sent_back(*moments: str) -> dict[str, Any]:
    history = [{"action": "REQUEST_REVISION", "at": utc_text(moment), "note": "고쳐 주세요"} for moment in moments]
    return {"drawing_status": "RETURNED", "drawing_transfer_history": history}


def test_처음_그리는_도면은_도면_단계가_된_날부터_센다(seller):
    number = put_order(seller, "DRAWING", stage_at="2026-12-21T09:00")
    assert _rows(seller) == [
        {"id": number, "name": "가상손님", "days": 3, "just_now": False, "kind": "construction", "due": ""},
    ]


def test_고쳐_달라고_한_도면은_마지막으로_부탁한_날부터_센다(seller):
    number = put_order(seller, "DRAWING", **_sent_back("2026-12-20T10:00", "2026-12-23T10:00"))
    assert _days(seller) == {number: 1}


def test_확인했던_도면은_확인한_날부터_센다(seller):
    number = put_order(
        seller, "CONFIRM", drawing_status="CONFIRMED", drawing_confirmed_at=_server_text("2026-12-22T00:30"),
    )
    assert _days(seller) == {number: 2}


@pytest.mark.parametrize("doc", [
    {"drawing_status": "RETURNED"}, {"drawing_status": "RETURNED", "drawing_transfer_history": ["글"]},
    {"drawing_status": "CONFIRMED", "drawing_confirmed_at": "어제쯤"}, {"drawing_status": "CONFIRMED"},
])
def test_부탁하거나_확인한_때를_모르면_단계가_된_날부터_센다(seller, doc):
    number = put_order(seller, "DRAWING", stage_at="2026-12-22T09:00", **doc)
    assert _days(seller) == {number: 2}


def test_생산에_들어간_주문은_고쳐_달라고_한_것만_나온다(seller):
    asked = put_order(seller, "PRODUCTION", **_sent_back("2026-12-23T10:00"))
    put_order(seller, "PRODUCTION")
    assert _days(seller) == {asked: 1}


def test_이미_온_도면은_안_나온다(seller):
    drawing = put_order(seller, "DRAWING")
    put_order(seller, "DRAWING", **arrived("2026-12-23T10:00"))
    put_order(seller, "DRAWING", drawing={"status": "TRANSFERRED"})
    assert list(_days(seller)) == [drawing]


@pytest.mark.parametrize("status", ["WAITING", "IN_PROGRESS"])
def test_AS_도면은_부탁한_날부터_센다(seller, status):
    number = _put_as(seller, as_round(status))
    assert _days(seller) == {number: 4}


def test_고쳐_달라고_한_AS_도면은_그날부터_센다(seller):
    number = _put_as(seller, as_round(
        "RETURNED", ("TRANSFER", "2026-12-21T10:00", ""), ("REQUEST_REVISION", "2026-12-22T10:00", "다시"),
    ))
    assert _days(seller) == {number: 2}


def test_이미_왔거나_끝났거나_앞선_AS_의_도면은_안_나온다(seller):
    _put_as(seller, as_round("TRANSFERRED"))
    _put_as(seller, as_round("CONFIRMED"))
    _put_as(seller, as_round("WAITING"), state="COMPLETED")
    _put_as(seller, as_round("WAITING", cycle_id="cycle-0"))
    _put_as(seller)
    assert _days(seller) == {}


def test_원래_도면과_AS_도면을_함께_그리면_한_줄이고_먼저_시작한_쪽부터_센다(seller):
    as_first = _put_as(seller, as_round("WAITING"), stage="PRODUCTION", **_sent_back("2026-12-23T10:00"))
    drawing_first = _put_as(seller, as_round("WAITING"), stage="PRODUCTION", **_sent_back("2026-12-18T10:00"))
    assert _days(seller) == {drawing_first: 6, as_first: 4}


def test_시공일이_빠른_것부터_서고_미정은_맨_뒤다(seller):
    undated = put_order(seller, "DRAWING", stage_at="2026-12-01T09:00")
    far = put_order(seller, "DRAWING", built="2027-01-20", stage_at="2026-12-10T09:00")
    near = put_order(seller, "DRAWING", built="2026-12-28", stage_at="2026-12-23T09:00")
    assert [(row["id"], row["due"]) for row in _rows(seller)] == [
        (near, "2026-12-28"), (far, "2027-01-20"), (undated, ""),
    ]


@pytest.mark.parametrize(("built", "shown"), [
    ("2026-12-23", []), ("2026-12-24", ["2026-12-24"]), ("2026-12-10,2026-12-29", ["2026-12-29"]),
])
def test_시공일이_지난_주문은_빼고_오늘이거나_또_갈_날이_있으면_둔다(seller, built, shown):
    put_order(seller, "DRAWING", built=built)
    assert [row["due"] for row in _rows(seller)] == shown


@pytest.mark.parametrize(("visit", "shown"), [
    ("2026-12-23", []), ("2026-12-26", [("as", "2026-12-26")]), ("", [("as", "")]),
])
def test_AS_도면은_시공일이_지났어도_방문일로_가른다(seller, visit, shown):
    _put_as(seller, as_round("WAITING"), built="2026-11-30", schedule={
        "construction": {"date": "2026-11-30"}, "as_visit": {"date": visit},
    })
    assert [(row["kind"], row["due"]) for row in _rows(seller)] == shown


def test_날이_같으면_오래된_것부터_서고_언제부터인지_모르는_것은_맨_위다(seller):
    new = put_order(seller, "DRAWING", stage_at="2026-12-23T09:00")
    later = put_order(seller, "DRAWING", stage_at="2026-12-20T15:00")
    sooner = put_order(seller, "DRAWING", stage_at="2026-12-20T09:00")
    unknown = put_order(seller, "DRAWING")
    db_session.get(Order, unknown).erp_stage_updated_at = None
    db_session.commit()
    assert [row["id"] for row in _rows(seller)] == [unknown, sooner, later, new]
    assert _days(seller)[unknown] is None


def test_자정을_넘기면_하루지만_한_시간_안이면_방금이다(seller):
    put_order(seller, "DRAWING", stage_at="2026-12-23T23:50")
    after_midnight = NOW.replace(hour=0, minute=10)
    assert [(row["days"], row["just_now"]) for row in _rows(seller, after_midnight)] == [(1, True)]


@pytest.mark.parametrize("broken", [
    {"history": "글"}, {"history": [None]}, {"opened_at": "어제쯤"}, {"opened_at": 3, "history": None},
])
def test_깨진_AS_도면이_있어도_다른_주문은_나온다(seller, broken):
    fine = put_order(seller, "DRAWING")
    _put_as(seller, {**as_round("WAITING"), **broken})
    assert fine in _days(seller)
