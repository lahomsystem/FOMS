"""받은 기록을 옛 코드와 똑같이 남기고, 같은 글은 한 번만 넘기는지 본다."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

from models import ChannelWebhookConflict, ChannelWebhookIntent, ChannelWebhookJob, ChannelWebhookReceipt
from tests.areas.channel_inbound.sides import NEW, OLD, SIDES, body_of, code, outcome, said

_NOW = datetime(2027, 1, 4, 3, 0, 0)
_PAYLOAD = {"type": "message", "entity": {"id": "m1", "plainText": "고객명: 홍길동"}}
_TABLES = (ChannelWebhookReceipt, ChannelWebhookIntent, ChannelWebhookJob, ChannelWebhookConflict)
#: 코드가 아니라 모델이 저장할 때의 시각을 스스로 적는 칸. 적혔는지만 본다.
_WRITTEN_BY_MODEL = {("channel_webhook_receipts", "created_at"), ("channel_webhook_conflicts", "created_at")}


def _rows(session: Any) -> dict[str, list[dict[str, Any]]]:
    """저장된 줄. 만들 때마다 달라지는 번호는 나온 차례로 바꾸고, 봉투는 풀어 본 글로 바꾼다."""
    session.expire_all()
    names: dict[str, str] = {}
    found = {}
    for table in _TABLES:
        found[table.__tablename__] = [
            {column.key: _plain(getattr(row, column.key), row, names)
             if (table.__tablename__, column.key) not in _WRITTEN_BY_MODEL else getattr(row, column.key) is not None
             for column in table.__table__.columns}
            for row in session.query(table).all()
        ]
    return found


def _plain(value: Any, row: Any, names: dict[str, str]) -> Any:
    if isinstance(value, dict):
        # 어느 쪽이 잠갔든 옛 코드로 풀어 본다
        opened = code("decrypt_webhook_payload", OLD)(value, content_hash=row.content_hash, source=row.source)
        return sorted(value), value["version"], value["alg"], value["aad_sha256"], opened
    if len(str(value)) == 36 and str(value).count("-") == 4:
        return names.setdefault(str(value), f"번호{len(names)}")
    return value


class _Next:
    """다음 일의 가짜. 정해 둔 답을 주거나 오류를 낸다."""

    def __init__(self, answer: Any) -> None:
        self.answer, self.got = answer, []

    def __call__(self, payload: dict) -> Any:
        self.got.append(payload)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def _run(session: Any, side: int, caplog: Any, payload: Any = _PAYLOAD, answer: Any = (200, {"log_id": 7}),
         now: datetime = _NOW) -> tuple[Any, ...]:
    caplog.clear()
    following = _Next(answer)
    result = outcome(code("accept_webhook", side), payload, body_of(payload), dispatch=following, now=now, session=session)
    if result[0] == "답" and "receipt_id" in result[1][1]:
        assert session.get(ChannelWebhookReceipt, result[1][1]["receipt_id"]) is not None
        result = result[1][0], result[1][1]["status"]
    return result, following.got, said(caplog)


@pytest.fixture(autouse=True)
def _still_clock(monkeypatch: pytest.MonkeyPatch, keys: None) -> None:
    later = _NOW + timedelta(seconds=1)
    monkeypatch.setattr("foms.services.channel_security.now_utc_naive", lambda: later)
    monkeypatch.setattr("foms.areas.channel_inbound.service.accept.now_utc_naive", lambda: later)


@pytest.mark.parametrize("answer", [
    (200, {"status": "received", "log_id": 7}), (200, {"status": "rejected_group"}), (299, {"log_id": "8"}), (300, {}),
    (503, {"error": "queue_unavailable"}), (199, {}), (200, None), (200, {"log_id": "x"}), ("x", {}), None,
    RuntimeError("넘기지 못함")])
def test_accept_saves_same(two_sessions: Any, caplog: Any, answer: Any) -> None:
    """다음 일이 되든 안 되든 답은 성공이고, 남는 줄이 같다."""
    old, new = (_run(two_sessions[side], side, caplog, answer=answer) for side in SIDES)
    assert new == old
    assert old[0] == (200, "accepted")
    rows = [_rows(session) for session in two_sessions]
    assert rows[NEW] == rows[OLD]
    assert [len(rows[OLD][table.__tablename__]) for table in _TABLES] == [1, 1, 1, 0]


@pytest.mark.parametrize("payload", [None, [], {}, "x", 0, [1]])
def test_not_a_letter_is_refused_same(two_sessions: Any, caplog: Any, payload: Any) -> None:
    old, new = (_run(two_sessions[side], side, caplog, payload=payload) for side in SIDES)
    assert new == old == (("답", (400, {"status": "invalid"})), [], [])


@pytest.mark.parametrize("payload", [{"entity": {}}, {"type": None}, {"type": 3}, {"type": ""}, {"type": "모르는 일"}])
def test_unknown_event_is_kept_same(two_sessions: Any, caplog: Any, payload: Any) -> None:
    old, new = (_run(two_sessions[side], side, caplog, payload=payload) for side in SIDES)
    assert new == old
    assert _rows(two_sessions[NEW]) == _rows(two_sessions[OLD])


@pytest.mark.parametrize("first, second", [(OLD, NEW), (NEW, OLD), (NEW, NEW), (OLD, OLD)])
@pytest.mark.parametrize("days, status, handed", [(0, "duplicate", 0), (30, "duplicate", 0), (30.001, "accepted", 1)])
def test_same_letter_is_handed_once_even_across_the_switch(two_sessions: Any, caplog: Any, first: int, second: int,
                                                           days: float, status: str, handed: int) -> None:
    """앞의 것을 옛 코드가 받고 뒤의 것을 새 코드가 받아도(거꾸로도) 한 번만 넘긴다."""
    session = two_sessions[0]
    _run(session, first, caplog)
    turned = {"entity": _PAYLOAD["entity"], "type": _PAYLOAD["type"]}  # 칸의 차례가 달라도 같은 글이다
    result, got, _ = _run(session, second, caplog, payload=turned, now=_NOW + timedelta(days=days))
    assert (result, len(got)) == ((200, status), handed)
    rows = _rows(session)
    assert len(rows["channel_webhook_receipts"]) == 1 + handed
    assert len(rows["channel_webhook_conflicts"]) == 1 - handed


@pytest.mark.parametrize("first, second", [(OLD, NEW), (NEW, OLD), (NEW, NEW)])
def test_another_letter_is_handed_again(two_sessions: Any, caplog: Any, first: int, second: int) -> None:
    """글자 하나만 달라도 다른 글이다. 같은 글로 보면 손님 글이 사라진다."""
    session = two_sessions[0]
    _run(session, first, caplog)
    other = {**_PAYLOAD, "entity": {**_PAYLOAD["entity"], "id": "m2"}}
    result, got, _ = _run(session, second, caplog, payload=other)
    assert (result, got) == ((200, "accepted"), [other])


def test_duplicate_points_at_the_latest_receipt_same(two_sessions: Any, caplog: Any) -> None:
    """같은 글을 받은 기록이 둘이면 가장 최근 것에 또 왔다고 적는다."""
    for side in SIDES:
        session = two_sessions[side]
        # 나중 것을 먼저 넣어, 넣은 차례가 아니라 받은 때로 고르는지 본다
        for days in (31, 0):
            _run(session, side, caplog, now=_NOW + timedelta(days=days))
            if days:
                session.query(ChannelWebhookReceipt).update({"content_hash": "moved"})
        letter = session.query(ChannelWebhookReceipt).filter_by(accepted_at=_NOW).one().content_hash
        session.query(ChannelWebhookReceipt).update({"content_hash": letter})
        session.commit()
        status, body = code("accept_webhook", side)(_PAYLOAD, body_of(_PAYLOAD), dispatch=_Next(None),
                                                    now=_NOW + timedelta(days=1), session=session)
        latest = session.query(ChannelWebhookReceipt).filter_by(accepted_at=_NOW + timedelta(days=31)).one()
        assert (status, body) == (200, {"status": "duplicate", "receipt_id": str(latest.id)})


@pytest.mark.parametrize("key", ["", "zz", "11" * 31])
def test_without_envelope_key_same(two_sessions: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    monkeypatch.setenv("CHANNEL_WEBHOOK_ENVELOPE_KEY", key)
    old, new = (_run(two_sessions[side], side, caplog) for side in SIDES)
    assert new == old
    assert old[0] == ("답", (503, {"status": "unavailable"}))
    assert not any(_rows(two_sessions[NEW]).values())


@pytest.mark.parametrize("broken", ["query", "flush", "commit"])
def test_database_trouble_same(two_sessions: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, broken: str) -> None:
    """저장하지 못하면 503 으로 답하고, 한 줄도 남기지 않으며, 다음 일도 부르지 않는다."""

    def fail(*args: Any, **kwargs: Any) -> None:
        raise SQLAlchemyError("저장하지 못함")

    undone: list[Any] = []
    with monkeypatch.context() as patch:
        for session in two_sessions:
            patch.setattr(session, broken, fail)
            patch.setattr(session, "rollback", lambda undo=session.rollback, who=session: (undone.append(who), undo()))
        old, new = (_run(two_sessions[side], side, caplog) for side in SIDES)
    assert new[:2] == old[:2] == (("답", (503, {"status": "unavailable"})), [])
    assert [text for _, text in new[2]] == [text for _, text in old[2]]
    assert {level for level, _ in new[2]} == {"ERROR"}  # 옛 코드는 찾다가 난 오류를 경고로만 적는다. 경고는 세지 않아 저절로 옛 코드로 돌아가지 못한다
    assert undone == list(two_sessions)  # 되돌리지 않으면 그 뒤의 일이 모두 실패한다
    assert not any(_rows(two_sessions[NEW]).values()) and not any(_rows(two_sessions[OLD]).values())


def test_duplicate_note_failure_same(two_sessions: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """또 왔다고 적지 못해도 성공으로 답한다."""
    for side in SIDES:
        _run(two_sessions[side], side, caplog)

    def fail() -> None:
        raise SQLAlchemyError("저장하지 못함")

    with monkeypatch.context() as patch:
        for session in two_sessions:
            patch.setattr(session, "commit", fail)
        old, new = (_run(two_sessions[side], side, caplog) for side in SIDES)
    assert new == old
    assert old[0] == (200, "duplicate")
    assert _rows(two_sessions[NEW]) == _rows(two_sessions[OLD])
