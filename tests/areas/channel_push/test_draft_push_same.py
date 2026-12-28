"""쓰다 만 주문을 실측방으로 보내는 일이 옛 코드와 같은지 견준다. 보낸 글 · 파일 · 돌려준 답 · 로그를 모두 본다."""

from __future__ import annotations

import logging

import pytest

from foms.areas.channel_push.service import draft_push as new
from foms.services import channel_draft_push as old
from tests.areas.channel_push.outside import open_outside, same_logs



def _by(function):
    """보낸 직원의 번호를 ``by`` 로 받게 한다. ``user_id`` 는 ``same`` 이 요청한 사람을 받는 이름이라 겹친다."""
    return lambda by=None, **given: function(user_id=by, **given)


SEND = (_by(old.push_measure_room_for_draft), _by(new.push_measure_room_for_draft))
COLLECT = (old.collect_draft_measure_files, new.collect_draft_measure_files)
SD = {"parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}}, "site": {"address_full": "서울시 강남구"},
      "items": [{"product_name": "붙박이장"}]}


@pytest.fixture
def outside(app, monkeypatch, caplog):
    monkeypatch.setenv("CHANNEL_GROUP_MEASURE_ROOM", "room-1")
    caplog.set_level(logging.INFO)
    return open_outside(app)


def _files(count: int) -> list[dict]:
    return [{"filename": f"{number}.jpg", "url": f"https://files.example.com/{number}", "type": "image"} for number in range(count)]


@pytest.mark.parametrize(("note", "load_date"), [(None, ""), ("  ", ""), (" 날짜 바뀜\n시간 바뀜 ", "2026-08-13")])
def test_보낸_글과_답과_로그가_같다(outside, caplog, note, load_date) -> None:
    seen, _ = outside.same(SEND, sd=SD, files=_files(2), by=7, user_name="김철수", change_note=note, load_date=load_date)
    assert seen.result == {"sent": True, "error": None, "files_count": 2, "message_id": "m-1", "group_id": "room-1"}
    message = outside.sent()[0]
    assert message["group_id"] == "room-1" and "김철수" in message["bot_name"] and message["raise_on_error"] is True
    assert ("날짜 바뀜" in message["plain_text"]) is bool(load_date) is ("상차일 : 8월 13일" in message["plain_text"])
    assert [entry[1] for entry in same_logs(caplog)] == ["INFO"]


def test_파일은_스무_개까지만_나간다(outside) -> None:
    files = [None, "글자", {"filename": "주소 없음.jpg"}, {"url": "https://files.example.com/a"},
             {"filename": "b.MOV", "url": "https://files.example.com/b", "type": "video"},
             {"filename": "c.모름", "url": "https://files.example.com/c", "type": "video"},
             {"filename": "점없음", "url": "https://files.example.com/d", "type": None}, *_files(20)]
    seen, _ = outside.same(SEND, sd=SD, files=files)
    sent = outside.sent()[0]["files"]
    assert seen.result["files_count"] == len(sent) == 20
    assert [file["mime"] for file in sent[:4]] == ["image/jpeg", "video/quicktime", "video/mp4", "image/jpeg"]


@pytest.mark.parametrize(("room", "reply", "error", "group_id", "level"), [
    (None, None, "group_missing", None, "WARNING"), ("  ", None, "group_missing", None, "WARNING"),
    ("554075", None, "group_retired", None, "INFO"),
    ("room-1", RuntimeError("채널톡이 답하지 않음"), "send_failed", "room-1", "ERROR"),
    ("room-1", ValueError("뜻밖의 오류"), "send_failed", "room-1", "ERROR"),
    ("room-1", {"success": False, "error": "꺼짐"}, "not_sent", "room-1", "ERROR"),
    ("room-1", "글자", "not_sent", "room-1", "ERROR"), ("room-1", {}, "not_sent", "room-1", "ERROR"),
])
def test_보내지_못한_까닭과_로그가_같다(outside, monkeypatch, caplog, room, reply, error, group_id, level) -> None:
    if room is None:
        monkeypatch.delenv("CHANNEL_GROUP_MEASURE_ROOM")
    else:
        monkeypatch.setenv("CHANNEL_GROUP_MEASURE_ROOM", room)
    outside.reply = reply
    seen, _ = outside.same(SEND, sd=SD, files=_files(1), by=7)
    assert seen.result == {"sent": False, "error": error, "files_count": 0, "message_id": None, "group_id": group_id}
    assert len(outside.sent()) == (1 if group_id else 0)
    assert [entry[1] for entry in same_logs(caplog)] == [level]


def test_채널톡_설정이_없으면_아무것도_하지_않는다(outside) -> None:
    outside.configured = False
    seen, events = outside.same(SEND, sd=None, files=[], by=7)
    assert seen.result["error"] == "not_configured" and events == []


def test_초안에서_파일을_고르는_차례와_보관함에_묻는_것이_같다(outside) -> None:
    def item(*files):
        return {"attachments": list(files)}

    def file(name, key="tmp/1"):
        return {"filename": name, "tmp_key": key}

    outside.storage.missing = {"tmp/없음"}
    data = {"items": ["글자", {"attachments": "글자"}, item("글자", file("a.jpg"), file("b.pdf"), file("c.jpg", "tmp/없음"), file("", "x")),
                      item(file("d.mp4", " tmp/2 "), file("e.jpg", None))]}
    for payload in (data, {"data": data}):
        seen, _ = outside.same(COLLECT, payload)
        assert [found["filename"] for found in seen.result] == ["a.jpg", "d.mp4"]
    for payload in (None, {}, {"data": {"items": {}}}):
        assert outside.same(COLLECT, payload)[0].result == []
    many = {"items": [item(*(file(f"{number}.jpg") for number in range(25)))]}
    assert len(outside.same(COLLECT, many)[0].result) == 20
    outside.storage.has_url = False
    assert outside.same(COLLECT, data)[0].result == []
