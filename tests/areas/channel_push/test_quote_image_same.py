"""견적 그림을 견적서 방으로 보내는 일이 옛 코드와 같은지 견준다. 답 · 보관함에 한 일 · 보낸 글 · DB 줄 · 로그를 모두 본다."""

from __future__ import annotations

import io
import logging

import pytest
from werkzeug.test import EnvironBuilder

from foms.api.channel import channel_integration as old
from foms.areas.channel_push.routes import quote_image as new
from tests.areas.channel_push.outside import open_outside, same_logs, seed_order, seed_user

VIEWS = (old.api_channel_push_estimate, new.api_channel_push_estimate)
PNG = b"\x89PNG\r\n\x1a\n" + b"picture"
PUSHED = {"channeltalk_push_estimate": {"pushed": True, "pushed_at": "2026-09-01T10:00:00"}}


@pytest.fixture
def outside(app, monkeypatch, caplog):
    monkeypatch.setenv("CHANNEL_GROUP_ESTIMATE", "room-e")
    caplog.set_level(logging.INFO)
    return open_outside(app)


def _press(outside, order_id, image=(PNG, "estimate.png", "image/png"), user_id=None, **form):
    """그림을 올려 보내기를 누른다. 몸을 글자로 만들어 두어야 옛것이 읽은 그림을 새것도 처음부터 읽는다."""
    data = {name: value for name, value in {"order_id": order_id, **form}.items() if value is not None}
    if image:
        data["image"] = (io.BytesIO(image[0]), image[1], image[2])
    builder = EnvironBuilder(method="POST", data=data)
    environ = builder.get_environ()
    body = environ["wsgi.input"].read()
    request = {"path": "/api/channel/push-estimate", "method": "POST", "data": body, "content_type": environ["CONTENT_TYPE"]}
    seen, events = outside.same(VIEWS, request=request, user_id=user_id or seed_user())
    return seen.result.status_code, seen.result.get_json(), events, seen


def test_처음_보내면_그림을_넣고_보내고_주문에_적는다(outside, caplog) -> None:
    order_id = seed_order({"items": []})
    status, body, events, seen = _press(outside, order_id, change_note="처음에는 쓰지 않는 글")
    assert status == 200 and body["success"] is True
    assert [event[0] for event in events] == ["보관함 엶", "올림", "주소", "보냄"]
    assert events[1] == ("올림", f"estimate_{order_id}.png", f"estimate_push/{order_id}", PNG)
    message = outside.sent()[0]
    assert message["group_id"] == "room-e" and "[견적서] 홍길동" in message["plain_text"]
    assert "쓰지 않는 글" not in message["plain_text"]
    assert message["files"][0]["fileName"].startswith("담긴-estimate_")
    assert {"orders", "order_events"} <= set(seen.db)
    same_logs(caplog)


def test_다시_보내면_바뀐_내용을_붙인다(outside) -> None:
    status, _, _, seen = _press(outside, seed_order(PUSHED), change_note=" 금액 바뀜 ")
    assert status == 200 and "금액 바뀜" in outside.sent()[0]["plain_text"] and "orders" in seen.db


@pytest.mark.parametrize("name", ["", None])
def test_고객명이_비어도_같은_글을_보낸다(outside, name) -> None:
    status, *_ = _press(outside, seed_order({}, customer_name=name or " "))
    assert status == 200 and "[견적서]" in outside.sent()[0]["plain_text"]


@pytest.mark.parametrize(("length", "status"), [(0, 400), (None, 400), (1, 200), (500, 200), (501, 400)])
def test_다시_보낼_때_바뀐_내용의_길이를_똑같이_본다(outside, length, status) -> None:
    got, body, events, _ = _press(outside, seed_order(PUSHED), change_note=None if length is None else f"  {'가' * length} ")
    assert got == status and bool(events) is (status == 200) and "error" not in body


@pytest.mark.parametrize(("image", "message"), [
    (None, "이미지가 없습니다"), ((PNG, "a.jpg", "image/jpeg"), "PNG 형식만"), ((b"", "a.png", "image/png"), "비어 있습니다"),
    ((b"GIF89a--", "a.png", "image/png"), "올바른 PNG"), ((b"\x89PN", "a.png", "image/png"), "올바른 PNG"),
    ((PNG + bytes(15 * 1024 * 1024 - len(PNG) + 1), "a.png", "image/png"), "너무 큽니다"),
])
def test_그림이_잘못됐으면_같은_까닭으로_400_이다(outside, image, message) -> None:
    status, body, events, seen = _press(outside, seed_order({}), image)
    assert status == 400 and message in body["message"] and set(body) == {"success", "message"} and not events and not seen.db


def test_딱_십오_메가까지는_받는다(outside) -> None:
    assert _press(outside, seed_order({}), (PNG.ljust(15 * 1024 * 1024, b"0"), "a.png", "image/png"))[0] == 200


@pytest.mark.parametrize(("order_id", "status"), [(None, 400), ("", 400), ("999", 404), ("0", 404), ("abc", 500), (" 1.5", 500)])
def test_주문_번호가_잘못됐을_때의_답이_같다(outside, caplog, order_id, status) -> None:
    got, _, events, _ = _press(outside, order_id)
    assert got == status and not events
    same_logs(caplog)


def test_휴지통에_있는_주문은_없는_주문이다(outside) -> None:
    assert _press(outside, seed_order({}, status="DELETED", deleted_at="2026-09-01 10:00:00"))[0] == 404


@pytest.mark.parametrize(("room", "status"), [(None, 503), (" ", 503), ("554075", 410)])
def test_보낼_방이_없으면_주문을_찾기_전에_멈춘다(outside, monkeypatch, caplog, room, status) -> None:
    if room is None:
        monkeypatch.delenv("CHANNEL_GROUP_ESTIMATE")
    else:
        monkeypatch.setenv("CHANNEL_GROUP_ESTIMATE", room)
    got, body, events, _ = _press(outside, "999")
    assert got == status and body["message"] == body["error"] and not events
    assert len(same_logs(caplog)) == 1


def test_채널톡_설정이_없으면_503_이다(outside) -> None:
    outside.configured = False
    assert _press(outside, "999")[0] == 503


def test_같은_것을_보내는_중이면_409_이고_아무것도_넣지_않는다(outside) -> None:
    asked = []
    for home in ("foms.api.channel.channel_integration", "foms.areas.channel_push.queries.push_slot"):
        outside.twin.swap(f"{home}:_try_claim_push_slot", lambda _db, order_id, kind: asked.append((order_id, kind)))
    order_id = seed_order(PUSHED)
    status, body, events, _ = _press(outside, order_id)
    assert status == 409 and body["error"] == "push_in_progress" and not events
    assert asked == [(order_id, "estimate")] * 2


@pytest.mark.parametrize(("answer", "message"), [
    ({"success": False, "message": "용량이 찼습니다"}, "용량이 찼습니다"), ({"success": False}, "업로드에 실패했습니다"), ({}, "업로드에 실패했습니다")])
def test_그림을_넣지_못하면_502_이고_보내지_않는다(outside, answer, message) -> None:
    outside.storage.upload_answer = answer
    status, body, events, seen = _press(outside, seed_order({}))
    assert status == 502 and message in body["error"] and events[-1][0] == "올림" and not seen.db


def test_그림의_이름이나_자리가_없는_답도_똑같이_다룬다(outside) -> None:
    outside.storage.upload_answer = {"success": True, "key": "k/1"}
    order_id, user_id = seed_order({}), seed_user()
    assert _press(outside, order_id, user_id=user_id)[0] == 200
    assert outside.sent()[0]["files"][0]["fileName"] == f"estimate_{order_id}.png"
    outside.storage.upload_answer = {"success": True}
    assert _press(outside, seed_order({}), user_id=user_id)[0] == 500


@pytest.mark.parametrize("delete_error", [None, OSError("지우지 못함")])
@pytest.mark.parametrize(("break_it", "status"), [
    ("url", 502), (RuntimeError("채널톡이 답하지 않음"), 502), (ValueError("뜻밖의 오류"), 500), ({"success": False}, 502), ("글자", 502)])
def test_보내지_못하면_넣은_그림을_지우고_같은_번호로_답한다(outside, caplog, break_it, status, delete_error) -> None:
    if break_it == "url":
        outside.storage.has_url = False
    else:
        outside.reply = break_it
    outside.storage.delete_error = delete_error
    got, body, events, seen = _press(outside, seed_order({}))
    assert got == status and body["success"] is False and events[-1][0] == "지움" and not seen.db
    assert any("정리 실패" in entry[2] for entry in same_logs(caplog)) is bool(delete_error)


def test_보낸_뒤_적다가_실패하면_그림을_지우지_않고_방부터_보라고_한다(outside) -> None:
    def broken(*_args, **_named):
        raise ValueError("적지 못함")

    for home in ("foms.api.channel.channel_integration", "foms.areas.channel_push.service.push_record"):
        outside.twin.swap(f"{home}:_record_push_metadata", broken)
    status, body, events, _ = _press(outside, seed_order({}))
    assert status == 502 and body["maybe_sent"] is True and "적지 못함" not in str(body) and events[-1][0] == "보냄"


@pytest.mark.parametrize("document", [None, {"channeltalk_push_estimate": None}, {"channeltalk_push_estimate": "글자"}, ["목록"]])
def test_주문_문서가_비었거나_이상해도_같다(outside, document) -> None:
    _press(outside, seed_order(document))


def test_볼_권한이_없으면_둘_다_막는다(outside) -> None:
    assert _press_by_viewer(outside).status_code == 302 and not outside.events


def _press_by_viewer(outside):
    request = {"path": "/api/channel/push-estimate", "method": "POST", "data": {"order_id": "1"}}
    return outside.same(VIEWS, request=request, user_id=seed_user("VIEWER"))[0].result
