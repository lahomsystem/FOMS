"""보내기 전 미리 보기가 옛 코드와 같은지 견준다. 글과 파일의 차례, 보관함에 묻는 차례까지 본다."""

from __future__ import annotations

import random

import pytest

from foms.api.channel import channel_integration as old
from foms.areas.channel_push.routes import preview as new
from tests.areas.channel_push.outside import open_outside, seed_order, seed_user

VIEWS = (old.api_channel_push_preview, new.api_channel_push_preview)


@pytest.fixture
def outside(app):
    return open_outside(app)


def _look(outside, user_id=None, **query):
    request = {"path": "/api/channel/push-preview", "query_string": query}
    seen, events = outside.same(VIEWS, request=request, user_id=user_id or seed_user())
    assert not seen.db
    return seen.result.status_code, seen.result.get_json(), events


def _attach(order_id, category, count, **columns) -> None:
    """첨부를 심는다. 칸에 함수를 주면 몇 번째인지 넣어 부른다."""
    from db import db_session
    from models import OrderAttachment

    for number in range(count):
        plain = {"filename": f"{number}.jpg", "file_type": "image", "storage_key": f"orders/{category}/{number}.jpg"}
        cells = {name: value(number) if callable(value) else value for name, value in {**plain, **columns}.items()}
        db_session.add(OrderAttachment(order_id=order_id, category=category, **cells))
        db_session.flush()
    db_session.commit()


def _as_document(**push) -> dict:
    log = [{"id": f"al_{number}", "type": kind, "text": f"{kind} 글", "ts": f"2026-08-{number:02d}T10:00:00", "round": 1, "cycle_id": "c-1"}
           for number, kind in ((1, "reception"), (2, "plan"), (3, "call"))]
    return {"shipment": {"as_content": "문짝 처짐", "as_log": [*log, "글자", {"type": "memo", "text": "번호 없음"}]},
            "as_lifecycle": {"current_cycle_id": "c-1"}, **push}


@pytest.mark.parametrize("query", [
    {"push_kind": "drawing"}, {"push_kind": " 없는 종류 ", "order_id": "1"}, {}, {"order_id": ""}, {"order_id": "abc"}, {"order_id": "-1"},
    {"order_id": "0", "push_kind": "drawing_room"}, {"order_id": "1.5"}])
def test_잘못_물으면_같은_까닭으로_400_이다(outside, query) -> None:
    status, body, events = _look(outside, **query)
    assert status == 400 and body["success"] is False and not events


def test_없는_주문과_휴지통에_있는_주문은_404_다(outside) -> None:
    user_id = seed_user()
    assert _look(outside, user_id, order_id="999")[0] == 404
    gone = seed_order({}, status="DELETED", deleted_at="2026-09-01 10:00:00")
    assert _look(outside, user_id, order_id=str(gone), push_kind="drawing_room")[0] == 404


def test_AS_미리_보기의_글과_파일이_같다(outside) -> None:
    order_id = seed_order(_as_document())
    _attach(order_id, "as", 6, as_log_id=lambda number: ["al_1", "al_2", None, "al_9", "al_3", "al_1"][number],
            sort_order=lambda number: [2, None, None, 1, 0, 1][number],
            thumbnail_key=lambda number: f"thumb/{number}" if number % 2 else None,
            file_type=lambda number: "video" if number == 4 else "image",
            storage_key=lambda number: "" if number == 2 else f"orders/as/{number}.jpg")
    _attach(order_id, "drawing", 1)
    status, body, events = _look(outside, order_id=f" {order_id} ")
    assert status == 200 and "방안: plan 글" in body["text"] and body["resend"] is False
    assert {file["source"] for file in body["files"]} >= {"1차 · 방안 8/2", "이전 첨부"} and len(body["files"]) == 5
    assert events[0] == ("보관함 엶",)


@pytest.mark.parametrize("count", [40, 41, 55])
def test_첨부가_마흔_개를_넘어도_같은_것을_보인다(outside, count) -> None:
    order_id = seed_order(_as_document())
    _attach(order_id, "as", count, as_log_id=lambda number: "al_1" if number < 3 else None)
    files = _look(outside, order_id=order_id, push_kind="as")[1]["files"]
    assert len(files) >= 40 and [file["selected"] for file in files] == sorted((file["selected"] for file in files), reverse=True)


@pytest.mark.parametrize("push", [{"pushed": True}, {"pushed": True, "cycle_id": "c-1", "max_attachment_id": 2}, {"pushed": True, "cycle_id": "c-0"}, "글자"])
def test_이미_보낸_AS_건도_같다(outside, push) -> None:
    order_id = seed_order(_as_document(channeltalk_push_as=push))
    _attach(order_id, "as", 4, as_log_id=lambda number: "al_2" if number > 1 else None)
    _look(outside, order_id=order_id)


@pytest.mark.parametrize("document", [None, {}, "글자", {"shipment": None}, {"shipment": {"as_log": "글자"}}])
def test_주문_문서가_비었어도_같다(outside, document) -> None:
    order_id, user_id = seed_order(document), seed_user()
    _attach(order_id, "as", 2)
    for kind in ("as", "drawing_room"):
        _look(outside, user_id, order_id=order_id, push_kind=kind)


def test_아무렇게나_섞은_AS_첨부의_차례가_같다(outside) -> None:
    dice, user_id = random.Random(7), seed_user()
    for _ in range(15):
        order_id = seed_order(_as_document(channeltalk_push_as=dice.choice([None, {"pushed": True, "cycle_id": "c-1"}])))
        _attach(order_id, "as", dice.randrange(60), as_log_id=lambda _n: dice.choice(["al_1", "al_2", "al_3", None, "al_9"]),
                sort_order=lambda _n: dice.choice([None, 0, 1, 2]))
        assert _look(outside, user_id, order_id=order_id)[0] == 200


@pytest.mark.parametrize("room", [None, "room-9"])
def test_도면방_미리_보기의_글과_파일과_개인방이_같다(outside, room) -> None:
    user_id = seed_user(name="이영희", channel_drawing_group_id=room)
    order_id = seed_order({"items": [{"product_name": "붙박이장"}]}, manager_name="이영희")
    _attach(order_id, "drawing", 3, thumbnail_key=lambda number: "thumb/d" if number else None)
    status, body, _ = _look(outside, user_id, order_id=order_id, push_kind="drawing_room")
    assert status == 200 and body["manager_room_group_id"] == room and body["files_count"] == len(body["files"])
