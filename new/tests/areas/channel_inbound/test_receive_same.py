"""접수 기록과 대기열에 넣는 일이 옛 코드와 같은지 본다."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest

from foms.areas.channel_inbound.queries.event_log import reclaim_stale_processing
from foms.persistence.main.models import ChannelInboundEventLog
from foms.services.channel_inbound import _reclaim_stale_processing
from tests.areas.channel_inbound.sides import SIDES, code, outcome, patch_both, said

_STATUSES = ("received", "queue_enqueue_failed", "worker_processing", "created", "accepted", "parse_failed",
             "rejected_signature", "rejected_replay", "rejected_group", "ignored_duplicate", "user_chat_handled",
             "dry_run_completed", "worker_processing_failed")
_WRITTEN_BY_MODEL = {"id", "received_at", "created_at", "updated_at"}


@pytest.fixture
def queued(monkeypatch: pytest.MonkeyPatch, keys: None) -> dict[str, Any]:
    """대기열의 가짜. ``ok`` 를 False 로 두면 넣지 못한다."""
    state: dict[str, Any] = {"ok": True, "ids": []}

    def enqueue(log_id: int) -> bool:
        state["ids"].append(log_id)
        return state["ok"]

    patch_both(monkeypatch, "enqueue", enqueue)
    return state


def _rows(session: Any) -> list[dict[str, Any]]:
    session.expire_all()
    return [{column.key: getattr(row, column.key) for column in ChannelInboundEventLog.__table__.columns
             if column.key not in _WRITTEN_BY_MODEL}
            for row in session.query(ChannelInboundEventLog).order_by(ChannelInboundEventLog.id)]


def _run(session: Any, side: int, queued: dict[str, Any], caplog: Any, payload: Any, monkeypatch: Any) -> tuple[Any, ...]:
    caplog.clear()
    queued["ids"].clear()
    for place in ("foms.services.channel_inbound.get_db", "foms.areas.channel_inbound.service.receive.get_db"):
        monkeypatch.setattr(place, lambda: session)
    result = outcome(code("receive_webhook", side), payload)
    session.rollback()
    return result, list(queued["ids"]), said(caplog), _rows(session)


_LETTERS: dict[str, Any] = {
    "번호가 있는 글": {"id": "e1", "type": "message", "entity": {"id": "m1", "chatId": "g1"}},
    "eventId 만 있는 글": {"eventId": "e2", "type": "group", "entity": {"channelId": "g2"}},
    "글 번호만": {"type": "message", "entity": {"id": "m2"}, "ref": {"id": "g3"}},
    "아무 번호도 없음": {"type": "message", "entity": {"plainText": "글"}},
    "종류도 없음": {"entity": {"id": "m3"}},
    "빈 entity": {"id": "e4", "entity": {}},
    "손님 상담 글": {"id": "e5", "type": "message", "entity": {"id": "m5", "chatId": "u1", "chatType": "userChat"}},
    "entity 가 null": {"id": "e6", "entity": None},
    "entity 가 글자": {"id": "e7", "entity": "x"},
    "ref 가 null": {"id": "e8", "entity": {}, "ref": None},
    "숫자 번호": {"id": 12, "entity": {"id": 5, "chatId": 9}},
}


@pytest.mark.parametrize("ok", [True, False])
@pytest.mark.parametrize("groups", [None, "", "g1", " g1 , u9 ,", ",", " ", "\n\t"], ids=repr)
@pytest.mark.parametrize("name", _LETTERS)
def test_first_letter_same(two_sessions: Any, queued: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch,
                           name: str, groups: str | None, ok: bool) -> None:
    if groups is not None:
        monkeypatch.setenv("CHANNEL_ALLOWED_GROUP_IDS", groups)
    queued["ok"] = ok
    old, new = (_run(two_sessions[side], side, queued, caplog, _LETTERS[name], monkeypatch) for side in SIDES)
    assert new == old


@pytest.mark.parametrize("payload", [*_LETTERS.values(), {}, {"id": "", "eventId": 0, "type": None, "entity": {"id": "0"}}])
def test_names_of_a_letter_same(payload: Any) -> None:
    old, new = (outcome(code("extract_keys", side), payload) for side in SIDES)
    assert new == old


@pytest.mark.parametrize("ok", [True, False])
@pytest.mark.parametrize("minutes", [None, 9.9, 10.1])
@pytest.mark.parametrize("status", _STATUSES)
def test_letter_that_came_before_same(two_sessions: Any, queued: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch,
                                      status: str, minutes: float | None, ok: bool) -> None:
    """이미 접수한 글이 또 오면, 덜 끝났거나 오래 멈춘 것만 대기열에 다시 넣는다."""
    queued["ok"] = ok
    received = datetime.now() - timedelta(minutes=30)
    started = None if minutes is None else datetime.now() - timedelta(minutes=minutes)
    for session in two_sessions:
        session.add(ChannelInboundEventLog(provider_event_id="e1", dedupe_key="evt_e1", creation_key="crt_e1",
                                           payload_hash="h", raw_payload={}, status=status, received_at=received,
                                           processed_at=started))
        session.commit()
    letter = _LETTERS["번호가 있는 글"]
    old, new = (_run(two_sessions[side], side, queued, caplog, letter, monkeypatch) for side in SIDES)
    assert new == old
    assert len(old[3]) == 1
    waiting = status in ("received", "queue_enqueue_failed", "dry_run_completed", "worker_processing_failed")
    stuck = status == "worker_processing" and (minutes is None or minutes > 10)
    assert bool(old[1]) is (waiting or stuck)


@pytest.mark.parametrize("now_is, revived", [("worker_processing", True), ("accepted", False), ("received", False)])
def test_only_the_stuck_one_is_revived_same(two_sessions: Any, now_is: str, revived: bool) -> None:
    """멈춘 접수 하나만 되살린다. 그 사이 끝난 접수를 되살리면 주문이 두 번 만들어진다."""
    long_ago = datetime.now() - timedelta(minutes=30)
    for session, revive in zip(two_sessions, (_reclaim_stale_processing, reclaim_stale_processing), strict=True):
        logs = [ChannelInboundEventLog(provider_event_id=name, dedupe_key=name, creation_key=f"c-{name}", payload_hash="h",
                                       raw_payload={}, status=status, received_at=long_ago, processed_at=long_ago)
                for name, status in (("mine", now_is), ("other", "worker_processing"))]
        session.add_all(logs)
        session.commit()
        assert revive(session, logs[0].id) is revived
        assert [row["status"] for row in _rows(session)] == ["received" if revived else now_is, "worker_processing"]
