"""초안 올리기 · 채널톡 읽기의 드문 갈래(가림 실패 · 기록 실패 · 재시도 소진)를 옛 코드와 새 코드에 견준다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from tests.areas.assistant.test_quiet_learning import boom, both, note, sides

NOW = datetime.datetime(2026, 11, 2, 3, 0, tzinfo=datetime.timezone.utc)
BODY = "홍길동 010-0000-0000 합성 글"


def _ctx(session, log):
    summary = SimpleNamespace(stored=0, not_allowed=0, posted=0, unverified=0, failed=0, skipped={})
    return SimpleNamespace(session=session, now=NOW, summary=summary, mode="store",
                           stop=SimpleNamespace(check=lambda: log.append("멈춤 확인")),
                           skip=lambda _row, code: log.append(("건너뜀", code)) or "멈춤값")


@pytest.mark.parametrize("memo", [True, False])
def test_가림_실패면_두_길_모두_같게_건너뛴다(monkeypatch, caplog, memo):
    def stubs(module, log):
        leak = boom(module.MaskLeak({"phone": 1}))
        return {"memo_on": lambda _ctx: memo, "memo_allowed": lambda _chat: memo,
                "mark_stored": leak, "mark_posting": leak}

    def run(module, session):
        log: list = []
        answer = module.place(_ctx(session, log), "row", "c1", draft=BODY, staff_note="", masked=BODY,
                              warnings=())
        return answer, log

    answer, _log, notes = both(monkeypatch, caplog, "drafting_post", run, stubs)
    assert "멈춤값" in str(answer) and BODY not in str(notes)


@pytest.mark.parametrize("guard", [None, "off"])
@pytest.mark.parametrize("failing", ["mark_posted", "set_draft_mode"])
def test_올림_기록을_못_적을_때가_같다(monkeypatch, caplog, guard, failing):
    def stubs(module, log):
        calls = []

        def fail_once(*_args, **_kwargs):
            calls.append(1)
            log.append("쓰기")
            if len(calls) == 1:
                raise module.TurnStateError("합성 상태")

        made = {"mark_posted": note(log, "올림"), "set_draft_mode": note(log, "스위치")}
        made[failing] = fail_once
        return made

    both(monkeypatch, caplog, "drafting_post",
         lambda module, session: module._record_posted(_ctx(session, []), "row", "c1", "m1", None, guard), stubs)


def _pass(module, session, log, photos):
    made = object.__new__(module.DraftPass)
    made.session, made.now = session, NOW
    made.stop = SimpleNamespace(check=lambda: log.append("멈춤 확인"))
    made.summary = SimpleNamespace(skipped={})
    made.photos = photos
    return made


@pytest.mark.parametrize("error", ["BrainError", "MaskLeak"])
def test_배우기만_할_때_사진_읽기가_실패해도_같다(monkeypatch, caplog, error):
    def stubs(module, log):
        return {"mark_skipped": note(log, "건너뜀"), "record_brain_result": note(log, "씀")}

    def run(module, session):
        exc = module.BrainError("code_x") if error == "BrainError" else module.MaskLeak({"phone": 1})
        made = _pass(module, session, [], boom(exc))
        return made.learn_only(SimpleNamespace(id=1, chat_id="c1"), []), made.summary.skipped

    both(monkeypatch, caplog, "drafting_pass", run, stubs)


def test_건너뛸_때_가린_글이_새면_글_없이_적는다(monkeypatch, caplog):
    def stubs(module, log):
        def mark(row, *, reason, check_codes, now, masked_draft=None):
            log.append(("건너뜀", reason, masked_draft is None))
            if masked_draft is not None:
                raise module.MaskLeak({"phone": 1})
        return {"mark_skipped": mark}

    def run(module, session):
        made = _pass(module, session, [], None)
        return made.skip(SimpleNamespace(id=1, chat_id="c1"), "code_x", masked=BODY, halt="h"), made.summary.skipped

    _answer, log, notes = both(monkeypatch, caplog, "drafting_pass", run, stubs)
    assert ("건너뜀", "code_x", True) in log and BODY not in str(notes)


class _Budget:
    def acquire(self, _brand, _bucket):
        return 0

    def block(self, _brand, _delay):
        return None


def _reader(module, transport):
    return module.OpenApiReader(budget=_Budget(), transport=transport, sleep=lambda _seconds: None,
                                max_wait_seconds=10_000.0)


@pytest.mark.parametrize("status", [429, 500, 503, 404])
def test_채널톡이_계속_실패하면_같은_오류다(monkeypatch, caplog, status):
    def run(module, _session):
        response = SimpleNamespace(status_code=status, headers={}, json=lambda: {})
        return _reader(module, lambda *_a, **_k: response)._get("brand", "/p", {}, "list")

    answer, _log, _notes = both(monkeypatch, caplog, "channel_read", run,
                                lambda _module, _log: {"_open_api_headers": lambda _brand: {"x": "y"}})
    assert answer[0] == "오류" and answer[1] == "ChannelReadError"


def test_상담_글_목록의_틀린_칸은_같게_건너뛴다(monkeypatch, caplog):
    def run(module, _session):
        body = {module._MESSAGES_KEY: [None, "x", 3, {}]}
        response = SimpleNamespace(status_code=200, headers={}, json=lambda: body, content=b"{}")
        return _reader(module, lambda *_a, **_k: response).read_messages("brand", "c1")

    answer, _log, _notes = both(monkeypatch, caplog, "channel_read", run, lambda _module, _log: {
        "_open_api_headers": lambda _brand: {"x": "y"}, "channel_for_brand": lambda _brand: "ch",
        "note_remaining": lambda *_a: None, "_json_body": lambda response: response.json()})
    assert answer == ("답", ("list", []))


@pytest.mark.parametrize("patched", [True, False])
def test_두뇌_클라이언트를_못_만들면_같은_오류다(monkeypatch, caplog, patched):
    import anthropic

    from foms.core import ai

    monkeypatch.setattr(anthropic, "Anthropic", boom(anthropic.AnthropicError("자격 없음")))
    monkeypatch.setattr(ai, "_gevent_ssl", lambda: patched)
    old, _new = sides("brain")
    monkeypatch.setattr(old, "_gevent_ssl", lambda: patched)
    answer, _log, _notes = both(monkeypatch, caplog, "brain", lambda module, _session: module._default_client())
    assert answer[0] == "오류" and answer[1] == "BrainNotReady"
