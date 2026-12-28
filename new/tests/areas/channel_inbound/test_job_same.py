"""대기열에서 꺼낸 접수를 옛 코드와 똑같이 처리하고 적는지 본다."""

from __future__ import annotations

from typing import Any

import pytest

from foms.persistence.main.models import ChannelInboundEventLog
from foms.services import channel_client
from tests.areas.channel_inbound.sides import SIDES, code, outcome, patch_both, said

_ORDER = "고객명: 홍길동\n연락처: 010-0000-0000\n주소: 서울 어딘가 1\n제품: 책장"
_WHOLE = {"entity": {"plainText": _ORDER}}
_LETTERS: dict[str, Any] = {
    "주문 글": _WHOLE,
    "message 칸의 글": {"entity": {"message": _ORDER}},
    "연락처가 없음": {"entity": {"plainText": "고객명: 홍길동\n주소: 서울 어딘가 1\n제품: 책장"}},
    "주문이 아닌 글": {"entity": {"plainText": "안녕하세요"}},
    "글이 없음": {"entity": {}},
    "아무것도 없음": {},
    "entity 가 null": {"entity": None},
    "손님 상담 글": {"entity": {"chatType": "userChat", "plainText": _ORDER}},
}


@pytest.fixture
def outside(monkeypatch: pytest.MonkeyPatch, keys: None) -> dict[str, Any]:
    """직원방에 보내기 · 상담 넘기기 · 알림의 가짜."""
    state: dict[str, Any] = {"calls": [], "configured": True, "fail": None}

    def note(name: str, answer: Any = None) -> Any:
        def fake(*args: Any, **kwargs: Any) -> Any:
            state["calls"].append((name, [arg for arg in args if isinstance(arg, dict)], kwargs))
            if state["fail"] == name:
                raise RuntimeError(f"{name} 고장")
            return answer
        return fake

    send = note("보내기", {"success": True})
    monkeypatch.setattr(channel_client, "send_group_message", send)
    monkeypatch.setattr(channel_client, "is_configured", lambda: state["configured"])
    monkeypatch.setattr("foms.areas.channel_inbound.service.job.send_group_message", send)
    monkeypatch.setattr("foms.areas.channel_inbound.service.job.is_configured", lambda: state["configured"])
    patch_both(monkeypatch, "handle_user_chat_message", note("상담", "상담으로 넘김"))
    patch_both(monkeypatch, "alert_after_user_chat", note("알림"))
    return state


def _run(session: Any, side: int, outside: dict[str, Any], caplog: Any, monkeypatch: Any, letter: Any,
         **columns: Any) -> tuple[Any, ...]:
    outside["calls"].clear()
    for place in ("foms.services.channel_inbound.db_session", "foms.areas.channel_inbound.service.job.db_session"):
        monkeypatch.setattr(place, session)
    values = {"status": "received", "chat_type": "group", "source_chat_id": "g1", "creation_key": "crt_1", **columns}
    log = ChannelInboundEventLog(dedupe_key="evt_1", payload_hash="h", raw_payload=letter, **values)
    session.add(log)
    session.commit()
    caplog.clear()
    result = outcome(code("process_inbound_job", side), log.id)
    session.expire_all()
    row = session.get(ChannelInboundEventLog, log.id)
    left = {name: getattr(row, name) for name in ("status", "error_reason", "parsed_result", "receipt_state")}
    return result, left, row.processed_at is not None, list(outside["calls"]), said(caplog)


@pytest.mark.parametrize("create", [None, "true", "TRUE", "false", ""])
@pytest.mark.parametrize("name", _LETTERS)
def test_letter_is_closed_same(two_sessions: Any, outside: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch,
                               name: str, create: str | None) -> None:
    if create is not None:
        monkeypatch.setenv("CHANNEL_INBOUND_CREATE_ENABLED", create)
    old, new = (_run(two_sessions[side], side, outside, caplog, monkeypatch, _LETTERS[name]) for side in SIDES)
    assert new == old
    assert old[1]["status"] != "worker_processing"


@pytest.mark.parametrize("columns", [
    {"creation_key": None}, {"chat_type": "userChat"}, {"chat_type": " Group "}, {"source_chat_id": ""},
    {"status": "queue_enqueue_failed"}, {"status": "worker_processing"}, {"status": "accepted"}])
@pytest.mark.parametrize("name", ["주문 글", "주문이 아닌 글"])
def test_kind_of_receipt_same(two_sessions: Any, outside: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch,
                              name: str, columns: dict[str, Any]) -> None:
    monkeypatch.setenv("CHANNEL_INBOUND_CREATE_ENABLED", "true")
    old, new = (_run(two_sessions[side], side, outside, caplog, monkeypatch, _LETTERS[name], **columns) for side in SIDES)
    assert new == old


@pytest.mark.parametrize("name, fail", [("주문이 아닌 글", "보내기"), ("손님 상담 글", "상담"), ("손님 상담 글", "알림")])
def test_trouble_is_written_same(two_sessions: Any, outside: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch,
                                 name: str, fail: str) -> None:
    """도중에 실패해도 '처리 중'으로 남지 않는다."""
    outside["fail"] = fail
    old, new = (_run(two_sessions[side], side, outside, caplog, monkeypatch, _LETTERS[name]) for side in SIDES)
    assert new == old
    assert old[1]["status"] == "worker_processing_failed"


def test_processing_is_saved_first_and_broken_session_is_undone(
        two_sessions: Any, outside: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """처리하기 전에 '처리 중'을 저장하고, 도중에 DB 가 막혀도 되돌린 뒤 실패라고 적는다."""
    seen: list[tuple[str, bool]] = []

    def breaks(session: Any, _payload: Any) -> None:
        session.rollback()  # 저장하지 않은 것은 여기서 사라진다
        log = session.query(ChannelInboundEventLog).one()
        seen.append((log.status, log.processed_at is not None))
        session.add(ChannelInboundEventLog(dedupe_key=log.dedupe_key, payload_hash="h", raw_payload={}, status="received"))
        session.flush()

    patch_both(monkeypatch, "handle_user_chat_message", breaks)
    old, new = (_run(two_sessions[side], side, outside, caplog, monkeypatch, _LETTERS["손님 상담 글"]) for side in SIDES)
    assert seen == [("worker_processing", True)] * 2
    assert (new[0], new[1]["status"]) == (old[0], old[1]["status"]) == (("답", None), "worker_processing_failed")


def test_without_channel_keys_same(two_sessions: Any, outside: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    outside["configured"] = False
    old, new = (_run(two_sessions[side], side, outside, caplog, monkeypatch, _LETTERS["주문이 아닌 글"]) for side in SIDES)
    assert new == old
    assert not old[3]


def test_receipt_that_is_gone_same(two_sessions: Any, outside: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for place in ("foms.services.channel_inbound.db_session", "foms.areas.channel_inbound.service.job.db_session"):
        monkeypatch.setattr(place, two_sessions[0])
    answers = []
    for side in SIDES:
        caplog.clear()
        answers.append((outcome(code("process_inbound_job", side), 999), said(caplog)))
    assert answers[0] == answers[1]


@pytest.mark.parametrize("text", [
    "", _ORDER, "고객: 김철수\n전화: 010-0000-0000", "성함 이영희 / 연락처 01000000000", _ORDER + "\n금액: 1,000,000",
    "고객명:\n연락처:\n주소:\n제품:", "고객명: 홍길동\n고객명: 김철수\n연락처: 010-0000-0000\n주소: 가\n제품: 나",
    # 이름과 전화를 가리는 길이의 언저리, 전화처럼 긴 주소, 뒤에 붙은 빈칸
    "고객명: 홍  \n연락처: 010000000\n주소: 서울 어딘가 아주 긴 길 1  \n수주제품: 책장  ",
    "고객명: 김철\n연락처: 0200000000\n주소: 가\n수주제품: 붙박이장과 책장과 책상",
    "고객명: 이영희\n연락처: 01000000000\n주소: 가", "고객명: 이영희\n연락처: 010.0000.0000\n주소: 가"])
def test_order_text_same(text: str) -> None:
    old, new = (outcome(code("parse_order_text", side), text) for side in SIDES)
    assert new == old
