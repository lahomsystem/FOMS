"""영업 '내 할 일'의 고객 컨펌 — 도면이 왔는데 고객 컨펌을 아직 못 받은 주문."""

from __future__ import annotations

import datetime
from typing import Any

import pytest
from sqlalchemy import event

from db import db_session
from foms.areas.my_tasks.schemas import Confirm
from foms.areas.my_tasks.service.confirms import confirms
from foms.areas.my_tasks.service.gather import gather
from models import Order, User
from tests.support.my_tasks_orders import NOW, arrived, board, make_seller, put_link, put_order, put_send

CAME = "2026-12-21T10:00"


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _rows(user: User, now: datetime.datetime = NOW) -> list[Confirm]:
    db_session.expire_all()
    return confirms(db_session, gather(db_session, user, now))


def _put(owner: User, *moments: str, stage: str = "DRAWING", **more: Any) -> int:
    return put_order(owner, stage, **{**arrived(*(moments or (CAME,))), **more})


def _said(user: User) -> tuple[str, str, str]:
    row, = _rows(user)
    return row["state"], row["since"], row["sub"]


def test_아직_안_보낸_도면은_온_날부터_센다(seller):
    number = _put(seller, built="2026-12-29")
    row, = _rows(seller)
    assert [file["name"] for file in row.pop("files")] == ["도면.png"]
    assert row == {
        "id": number, "name": "가상손님", "phone": "010-0000-0000", "round": "1차", "state": "unsent",
        "since": CAME, "days": 3, "just_now": False, "late": True, "sub": "고객에게 아직 안 보냄",
        "due": "2026-12-29", "can": ["send", "revise", "confirm"],
    }


@pytest.mark.parametrize(("views", "viewed", "opened"), [
    (2, "2026-12-19T09:30", "링크 열림 2번"), (0, "2026-12-19T09:30", "링크 열림 · 마지막 12/19 09:30"),
    (0, None, "링크 아직 안 열림"),
])
def test_보낸_도면은_보낸_날부터_세고_고객이_열었는지_적는다(seller, views, viewed, opened):
    number = _put(seller, "2026-12-18T10:00")
    link = put_link(number, "2026-12-18T14:10", by=seller, views=views, viewed=viewed)
    put_send(number, "2026-12-18T14:10", by=seller, token_id=link)
    assert _said(seller) == ("sent", "2026-12-18T14:10", f"12/18 14:10 알림톡 · {opened}")


@pytest.mark.parametrize(("views", "ending"), [(0, "보냈는지는 기록되지 않음"), (3, "링크 열림 3번")])
def test_링크만_만든_도면은_링크_만든_날부터_센다(seller, views, ending):
    put_link(_put(seller), "2026-12-23T16:00", by=seller, views=views)
    assert _said(seller) == ("link", "2026-12-23T16:00", f"12/23 16:00 링크만 만듦 · {ending}")


def test_회수한_링크는_안_만든_것으로_본다(seller):
    put_link(_put(seller), "2026-12-23T16:00", by=seller, revoked=True)
    assert _said(seller)[0] == "unsent"


def test_보낸_뒤에_링크를_새로_만들었으면_링크부터_센다(seller):
    number = _put(seller)
    put_send(number, "2026-12-22T10:00", by=seller)
    put_link(number, "2026-12-23T16:00", by=seller)
    assert _said(seller)[:2] == ("link", "2026-12-23T16:00")


def test_링크를_만든_뒤에_보냈으면_보낸_때부터_센다(seller):
    number = _put(seller)
    put_link(number, "2026-12-22T10:00", by=seller)
    put_send(number, "2026-12-23T16:00", by=seller)
    assert _said(seller)[:2] == ("sent", "2026-12-23T16:00")


def test_보내기에_실패했으면_까닭을_적고_도면이_온_날부터_센다(seller):
    put_send(_put(seller), "2026-12-23T11:05", by=seller, status="failed", error="invalid_phone")
    assert _said(seller) == ("failed", CAME, "12/23 11:05 알림톡 실패 · 번호 오류")


def test_보낸_뒤에_다시_보내다_실패했으면_뒤에_이어_적는다(seller):
    number = _put(seller)
    put_send(number, "2026-12-22T10:00", by=seller)
    put_send(number, "2026-12-23T11:05", by=seller, status="failed", error="balance")
    state, since, sub = _said(seller)
    assert (state, since) == ("sent", "2026-12-22T10:00")
    assert sub == "12/22 10:00 알림톡 · 링크 아직 안 열림 · 12/23 11:05 알림톡 실패 · 잔액 부족"


def test_실패한_뒤에_링크를_만들었으면_지난_실패는_적지_않는다(seller):
    number = _put(seller)
    put_send(number, "2026-12-22T10:00", by=seller, status="failed", error="balance")
    put_link(number, "2026-12-23T16:00", by=seller)
    assert _said(seller)[2] == "12/23 16:00 링크만 만듦 · 보냈는지는 기록되지 않음"


@pytest.mark.parametrize("unclear", [{"status": "in_flight"}, {"status": "failed", "error": "network"}])
def test_보냈는지_알_수_없으면_먼저_보낸_것이_있어도_확인해_달라고_한다(seller, unclear):
    number = _put(seller)
    put_send(number, "2026-12-22T10:00", by=seller)
    put_send(number, "2026-12-23T11:05", by=seller, **unclear)
    assert _said(seller) == (
        "unsure", "2026-12-23T11:05", "보냈는지 확인되지 않았습니다. 고객에게 먼저 확인해 주세요.",
    )


def test_보낸_뒤에_도면이_더_왔으면_추가로_온_날부터_센다(seller):
    doc = arrived("2026-12-19T10:00")
    more = {**doc["drawing_transfer_history"][0], "transferred_at": "2026-12-22 01:00:00"}
    number = put_order(seller, "DRAWING", **{**doc, "drawing_transfer_history": [*doc["drawing_transfer_history"], more]})
    put_send(number, "2026-12-20T10:00", by=seller)
    assert _said(seller) == ("append", "2026-12-22T10:00", "추가로 온 도면은 아직 안 보냄")


def test_고쳐서_다시_온_도면은_앞_도면을_보냈어도_아직_안_보낸_것이다(seller):
    number = _put(seller, "2026-12-19T10:00", "2026-12-23T10:00")
    put_send(number, "2026-12-20T10:00", by=seller)
    row, = _rows(seller)
    assert (row["round"], row["state"], row["since"]) == ("2차", "unsent", "2026-12-23T10:00")


@pytest.mark.parametrize(("now", "came", "days", "late", "just_now"), [
    ("2026-12-24T00:10", "2026-12-23T23:50", 1, False, True),
    ("2026-12-24T23:50", "2026-12-24T00:10", 0, False, False),
    ("2026-12-24T00:10", "2026-12-22T23:50", 2, True, False),
    ("2026-12-28T09:00", "2026-12-26T18:00", 2, True, False),
    ("2026-12-24T16:00", "2026-12-24T15:00", 0, False, False),
    ("2026-12-24T16:00", "2026-12-24T15:01", 0, False, True),
    ("2026-12-24T23:50", "2026-12-25T00:10", 0, False, False),
])
def test_날수는_한국_날짜로_주말까지_세고_이틀이면_늦은_것이다(seller, now, came, days, late, just_now):
    _put(seller, came)
    row, = _rows(seller, datetime.datetime.fromisoformat(now).replace(tzinfo=NOW.tzinfo))
    assert (row["days"], row["late"], row["just_now"]) == (days, late, just_now)


def test_보낸_이력이_없는_옛_주문은_단계가_된_날부터_센다(seller):
    put_order(seller, "DRAWING", stage_at="2026-12-23T09:00", drawing_status="TRANSFERRED")
    row, = _rows(seller)
    assert (row["round"], row["since"], row["days"], row["files"]) == ("", "2026-12-23T09:00", 1, [])


def test_시공일이_빠른_것부터_서고_미정은_맨_뒤다(seller):
    undated = _put(seller, "2026-12-01T10:00")
    far = _put(seller, "2026-12-10T10:00", built="2027-02-04")
    near = _put(seller, "2026-12-23T10:00", built="2026-12-31")
    assert [row["id"] for row in _rows(seller)] == [near, far, undated]


def test_시공일이_같으면_오래된_것부터_서고_언제부터인지_모르는_것은_맨_위다(seller):
    new, later, sooner = _put(seller, "2026-12-23T10:00"), _put(seller, "2026-12-20T15:00"), _put(seller, "2026-12-20T09:00")
    unknown = put_order(seller, "DRAWING", drawing_status="TRANSFERRED")
    db_session.get(Order, unknown).erp_stage_updated_at = None
    db_session.commit()
    rows = _rows(seller)
    assert [row["id"] for row in rows] == [unknown, sooner, later, new]
    assert (rows[0]["since"], rows[0]["days"], rows[0]["late"]) == ("", None, False)


@pytest.mark.parametrize(("built", "due"), [
    ("2026-12-20,2026-12-29", ["2026-12-29"]), ("2026-12-18,2026-12-23", []), ("2026-12-24", ["2026-12-24"]), (None, [""]),
])
def test_시공일이_지난_주문은_빼고_오늘이거나_또_갈_날이_있거나_미정이면_둔다(seller, built, due):
    _put(seller, built=built)
    assert [row["due"] for row in _rows(seller)] == due


@pytest.mark.parametrize("stage", ["COMPLETED", "AS"])
def test_시공이_끝난_옛_주문은_안_나온다(seller, stage):
    waiting_for_me = _put(seller)
    _put(seller, stage=stage)
    assert [row["id"] for row in _rows(seller)] == [waiting_for_me]


def test_옛_칸에만_왔다고_적혔거나_아직_안_온_도면은_안_나온다(seller):
    put_order(seller, "DRAWING", drawing={"status": "TRANSFERRED"})
    _put(seller, drawing_status="RETURNED")
    _put(seller, drawing_status="CONFIRMED")
    assert _rows(seller) == []


def test_파일이_없으면_보낼_수_없다(seller):
    _put(seller, drawing_current_files=[])
    assert _rows(seller)[0]["can"] == ["revise", "confirm"]


def test_담당_이름만_같고_다른_사람이_지정된_주문은_누를_수_없다(seller):
    other = make_seller("other", "다른영업")
    mine = _put(seller, "2026-12-20T10:00", assigned=False)
    _put(seller, assigned=False, assignments={"sales_assignee_user_ids": [other.id]})
    rows = _rows(seller)
    assert rows[0]["id"] == mine and rows[0]["can"] == ["send", "revise", "confirm"]
    assert rows[1]["can"] == []


@pytest.mark.parametrize("broken", [
    {"drawing_transfer_history": "글"}, {"drawing_transfer_history": ["글", None]}, {"drawing_current_files": "글"},
    {"drawing_transfer_history": [{"action": "TRANSFER", "transferred_at": "어제쯤", "files": "글"}]},
    {"assignments": {"sales_assignee_user_ids": 7}}, {"assignments": {"sales_assignee_user_ids": ["글", None]}},
    {"workflow": {"stage": "DRAWING", "current_quest": "글"}},
    {"workflow": {"stage": "DRAWING", "current_quest": {"owner_person": 7}}},
])
def test_깨진_문서가_있어도_다른_주문은_나온다(seller, broken):
    fine = _put(seller)
    odd = _put(seller, **broken)
    assert {row["id"] for row in _rows(seller)} == {fine, odd}


def test_주문이_늘어도_DB_를_더_읽지_않는다(seller):
    for _ in range(5):
        put_send(_put(seller), "2026-12-22T10:00", by=seller)
    db_session.expire_all()
    got = gather(db_session, seller, NOW)
    asked: list[str] = []
    engine = db_session.get_bind()

    def _count(_conn, _cursor, statement, *_rest) -> None:
        asked.append(statement)

    event.listen(engine, "before_cursor_execute", _count)
    try:
        assert len(confirms(db_session, got)) == 5
    finally:
        event.remove(engine, "before_cursor_execute", _count)
    assert asked == []


def test_보기만_하는_계정에는_누를_단추가_없다(app):
    looker = make_seller(role="VIEWER")
    put_order(looker, "CONFIRM", **arrived("2026-12-21T10:00"))
    assert [row["can"] for row in board(looker)["confirms"]] == [[]]


def test_저장된_파일을_가리키지_않는_옛_도면도_보낼_수_있다(app):
    seller = make_seller()
    put_order(seller, "CONFIRM", **{**arrived("2026-12-21T10:00"), "drawing_current_files": [{"filename": "옛도면.png"}]})
    row = board(seller)["confirms"][0]
    assert (row["files"], row["can"]) == ([], ["send", "revise", "confirm"])
