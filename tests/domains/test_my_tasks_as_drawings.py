"""영업 '내 할 일'의 AS 도면 — 도면팀이 보내서 확인을 기다리는 것."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.areas.my_tasks.schemas import AsDrawing
from foms.areas.my_tasks.service.as_drawings import as_drawings
from foms.areas.my_tasks.service.gather import gather
from models import User
from tests.support.my_tasks_orders import NOW, as_round, make_seller, opened_as, put_order

SENT = ("TRANSFER", "2026-12-23T11:20", "")


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _rows(user: User) -> list[AsDrawing]:
    db_session.expire_all()
    return as_drawings(gather(db_session, user, NOW))


def _numbers(user: User) -> list[int]:
    return [row["id"] for row in _rows(user)]


def _put_as(owner: User, *rounds: dict[str, Any], visit: str = "", state: str = "RECEIVED", **doc: Any) -> int:
    return put_order(owner, "COMPLETED", columns={"status": f"AS_{state}"}, **{
        **opened_as(*rounds, state=state), "schedule": {"as_visit": {"date": visit}}, **doc,
    })


def test_도면팀이_보낸_AS_도면이_나온다(seller):
    number = _put_as(seller, as_round("TRANSFERRED", SENT), visit="2026-12-26")
    assert _rows(seller) == [{
        "id": number, "name": "가상손님", "phone": "010-0000-0000", "round": "1차", "came_at": "2026-12-23T11:20",
        "what": "문짝 높이 15 줄임", "visit": "2026-12-26", "can": ["confirm", "revise"],
        "files": [{
            "no": 1, "key": "orders/1/as.png", "name": "AS.png", "pdf": False,
            "thumb": "/api/files/thumb/orders/1/as.png?w=640",
            "view": "/api/files/view/orders/1/as.png", "download": "/api/files/download/orders/1/as.png",
        }],
    }]


@pytest.mark.parametrize("status", ["WAITING", "IN_PROGRESS", "RETURNED", "CONFIRMED"])
def test_그리는_중이거나_이미_확인한_도면은_안_나온다(seller, status):
    waiting_for_me = _put_as(seller, as_round("TRANSFERRED", SENT))
    _put_as(seller, as_round(status, SENT))
    assert _numbers(seller) == [waiting_for_me]


def test_끝난_AS_의_도면은_안_나온다(seller):
    _put_as(seller, as_round("TRANSFERRED", SENT), state="COMPLETED")
    assert _numbers(seller) == []


def test_앞선_AS_때_그린_도면은_안_나온다(seller):
    _put_as(seller, as_round("TRANSFERRED", SENT, cycle_id="cycle-0"))
    unmarked = _put_as(seller, as_round("TRANSFERRED", SENT, cycle_id=""))
    assert _numbers(seller) == [unmarked]


def test_고쳐서_다시_온_도면에는_고쳐_달라고_한_글을_적는다(seller):
    _put_as(seller, as_round(
        "TRANSFERRED", ("TRANSFER", "2026-12-21T10:00", ""),
        ("REQUEST_REVISION", "2026-12-21T15:00", "손잡이 구멍 위치 확인"), SENT,
    ))
    row = _rows(seller)[0]
    assert (row["what"], row["came_at"]) == ("손잡이 구멍 위치 확인", "2026-12-23T11:20")


def test_고쳐_달라고_한_글이_비었으면_처음_부탁한_글을_적는다(seller):
    _put_as(seller, as_round("TRANSFERRED", ("REQUEST_REVISION", "2026-12-21T15:00", " "), SENT))
    assert _rows(seller)[0]["what"] == "문짝 높이 15 줄임"


def test_두_번째_부탁한_도면은_2차다(seller):
    _put_as(seller, as_round("CONFIRMED", SENT), as_round("TRANSFERRED", SENT, memo="서랍 추가"))
    assert [(row["round"], row["what"]) for row in _rows(seller)] == [("2차", "서랍 추가")]


@pytest.mark.parametrize(("visit", "shown"), [
    ("2026-12-24", ["2026-12-24"]), ("2026-12-30", ["2026-12-30"]), ("2026-12-23", []), ("", [""]),
])
def test_방문일이_지난_AS_도면은_빼고_미정은_둔다(seller, visit, shown):
    _put_as(seller, as_round("TRANSFERRED", SENT), visit=visit)
    assert [row["visit"] for row in _rows(seller)] == shown


def test_방문일이_빠른_것부터_서고_미정은_맨_뒤다(seller):
    undated = _put_as(seller, as_round("TRANSFERRED", ("TRANSFER", "2026-12-20T10:00", "")))
    far = _put_as(seller, as_round("TRANSFERRED", SENT), visit="2026-12-30")
    near = _put_as(seller, as_round("TRANSFERRED", SENT), visit="2026-12-26")
    assert _numbers(seller) == [near, far, undated]


def test_방문일이_같으면_먼저_온_것부터_서고_온_때를_모르는_것은_맨_위다(seller):
    unknown = _put_as(seller, as_round("TRANSFERRED"))
    old = _put_as(seller, as_round("TRANSFERRED", ("TRANSFER", "2026-12-21T10:00", "")))
    new = _put_as(seller, as_round("TRANSFERRED", SENT))
    assert _numbers(seller) == [unknown, old, new]
    assert _rows(seller)[0]["came_at"] == ""


def test_보낸_기록에_파일이_없으면_차수에_적힌_파일을_쓴다(seller):
    sent_empty = {"action": "TRANSFER", "at": "2026-12-23 02:20:00", "files": []}
    _put_as(seller, as_round("TRANSFERRED", history=[sent_empty]))
    assert [file["name"] for file in _rows(seller)[0]["files"]] == ["AS.png"]


def test_열쇠_없는_파일은_빼고_번호를_매기고_PDF_를_가린다(seller):
    files = [{"filename": "열쇠없음.png"}, "글", {"key": "orders/1/a.pdf"}, {"key": "orders/1/b.png", "filename": "나.png"}]
    _put_as(seller, as_round("TRANSFERRED", history=[{"action": "TRANSFER", "at": "2026-12-23 02:20:00", "files": files}]))
    assert [(file["no"], file["name"], file["pdf"]) for file in _rows(seller)[0]["files"]] == [
        (1, "a.pdf", True), (2, "나.png", False),
    ]


def test_주문을_고칠_수_없는_사람에게는_단추가_없다(app):
    drafter = make_seller("drafter", "시험도면", team="DRAWING")
    _put_as(drafter, as_round("TRANSFERRED", SENT))
    assert [row["can"] for row in _rows(drafter)] == [[]]


@pytest.mark.parametrize("broken", [
    {"history": "글"}, {"history": ["글", None]}, {"files": "글"}, {"no": "글"}, {"memo": 3},
    {"history": [{"action": "TRANSFER", "at": "어제쯤", "files": "글"}]}, {"cycle_id": 7},
])
def test_깨진_문서가_있어도_다른_주문은_나온다(seller, broken):
    fine = _put_as(seller, as_round("TRANSFERRED", SENT))
    _put_as(seller, {**as_round("TRANSFERRED"), **broken})
    assert fine in _numbers(seller)
