"""고친 까닭 · 넘김 메모 · 넘김 답 보내기의 드문 갈래를 옛 코드와 새 코드에 견준다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from tests.areas.assistant.test_quiet_learning import boom, both, note

NOW = datetime.datetime(2026, 11, 2, 3, 0, tzinfo=datetime.timezone.utc)


def _row(**extra):
    values = {"id": 7, "chat_id": "c1", "brand": "b", "last_user_message_id": "m1", "send_state": None,
              "state": "skipped", "memo_message_id": None, "handoff_reason": "r", "quote_lines": None}
    return SimpleNamespace(**{**values, **extra})


@pytest.mark.parametrize("rowcount, masked", [(0, "글"), (0, None), (1, None)])
def test_고친_까닭이_안_적히면_같은_답이다(monkeypatch, caplog, rowcount, masked):
    def stubs(module, log):
        return {"switches": lambda *_a, **_k: SimpleNamespace(detail=True), "_writer_gate": lambda *_a: _row(),
                "detail_text": lambda _detail: masked}

    def run(module, session):
        session.execute = lambda _query: SimpleNamespace(rowcount=rowcount)
        return module._save_detail(session, turn_id=7, user=SimpleNamespace(id=3), detail="글", now=NOW)

    both(monkeypatch, caplog, "edit_detail", run, stubs)


def test_사진_파일이_비면_같게_없다고_답한다(monkeypatch, caplog):
    def run(module, session):
        photo = SimpleNamespace(purged_at=None, storage_key="k", content_type="image/png")
        session.scalar = lambda _query: photo
        storage = SimpleNamespace(read_file_bytes=lambda _key: b"")
        return module.photo_for_view(session, turn_id=7, seq=0, user=SimpleNamespace(id=3), now=NOW, storage=storage)

    answer, _log, _notes = both(monkeypatch, caplog, "edit_detail", run,
                                lambda _module, _log: {"_is_admin": lambda _user: True})
    assert "not_found" in str(answer)


@pytest.mark.parametrize("stopping", [True, False])
def test_넘김_메모가_실패하면_같게_처리한다(monkeypatch, caplog, stopping):
    def stubs(module, log):
        return {"read_settings": boom(RuntimeError("합성 실패"))}

    def run(module, session):
        ctx = SimpleNamespace(session=session, stop=SimpleNamespace(is_set=lambda: stopping))
        return module._send(ctx, _row(), "code_x", (), None)

    answer, log, _notes = both(monkeypatch, caplog, "handoff_memo", run, stubs)
    assert log == ["rollback"] and answer[0] == ("오류" if stopping else "답")


def _view(module, session, *, manager_id="m", reader=None):
    session.get = lambda *_a, **_k: _row()
    return module.handoff_view(session, 7, chat_hint="c1", manager_id=manager_id, reader=reader or object())


@pytest.mark.parametrize("case", ["no_manager", "denied", "read_failed"])
def test_넘김_창을_못_여는_까닭이_같다(monkeypatch, caplog, case):
    def stubs(module, log):
        denied = module._r("token", 403, reason="x") if case == "denied" else None
        return {"_is_handoff_turn": lambda _row: True, "_gate": lambda *_a, **_k: (None, denied),
                "read_lines": boom(module.ChannelReadError("합성", status=503))}

    both(monkeypatch, caplog, "handoff_send",
         lambda module, session: _view(module, session, manager_id=None if case == "no_manager" else "m"), stubs)


@pytest.mark.parametrize("manager_id, denied, handoff_turn, state", [
    (None, False, True, None), ("m", True, True, None), ("m", False, False, None), ("m", False, True, "unknown"),
    ("m", False, True, None),
])
def test_고를_때_막히는_까닭이_같다(monkeypatch, caplog, manager_id, denied, handoff_turn, state):
    def stubs(module, log):
        send_state = module.SEND_UNKNOWN_STATE if state else None
        answer = module._r("token", 403, reason="x") if denied else None
        return {"_is_handoff_turn": lambda _row: handoff_turn,
                "_gate": lambda *_a, **_k: (SimpleNamespace(send_state=send_state), answer)}

    both(monkeypatch, caplog, "handoff_send",
         lambda module, session: module._open_for_choice(session, 7, chat_id="c1", manager_id=manager_id,
                                                         user_id=3)[1], stubs)


@pytest.mark.parametrize("manager_id, started", [(None, True), ("m", False), ("m", True)])
def test_보내기_시작_전에_막히면_같다(monkeypatch, caplog, manager_id, started):
    def stubs(module, log):
        return {"replace": lambda request, **_k: request, "_gate": lambda *_a, **_k: (_row(), None),
                "_closed": lambda _row_: None, "_validate": lambda _request: None,
                "_buttons_on": lambda _session: True, "chat_busy": lambda *_a: False,
                "start_sending": note(log, "시작", started), "_shown_ms": lambda _ms: None,
                "_started": note(log, "보냄", "끝")}

    def run(module, session):
        request = SimpleNamespace(manager_id=manager_id, turn_id=7, user_id=3, chat_id="c1", shown_ms=None)
        return module._send(session, request, secret_key="k", now=NOW, seen=None, reader=object(), sender=None)

    both(monkeypatch, caplog, "handoff_send", run, stubs)


@pytest.mark.parametrize("answered, still", [(None, True), (False, False)])
def test_보내기_직전에_멈추는_길이_같다(monkeypatch, caplog, answered, still):
    def stubs(module, log):
        empty = SimpleNamespace(spoken_texts=lambda: (), same_values=lambda: ())
        return {"read_lines": lambda *_a: [], "read_medium": lambda *_a: None, "_answered": lambda *_a: answered,
                "_latest": lambda _lines: "m1", "with_ontology": lambda *_a: empty, "load_approved": lambda *_a: None,
                "allowed_from": lambda _lines: (), "memo_snippets": lambda _lines: (),
                "customer_texts": lambda _lines: (), "check_draft": lambda *_a, **_k: SimpleNamespace(problems=[]),
                "switch_on": lambda _session: True, "_buttons_on": lambda _session: True,
                "still_sending": lambda *_a: still, "_back": note(log, "되돌림", "되돌렸다")}

    def run(module, session):
        request = SimpleNamespace(text="합성 답", who="직원", user_id=3, confirm=None)
        return module._started(session, _row(), request, previous=None, now=NOW, seen=None, reader=None,
                               sender=None, called=[], secret_key="k")

    both(monkeypatch, caplog, "handoff_send", run, stubs)
