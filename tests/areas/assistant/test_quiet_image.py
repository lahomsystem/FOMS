"""그림 읽기의 드문 갈래(대상 아닌 브랜드 · 시간 부족 · 거절 · 남이 먼저 집음)를 옛 코드와 새 코드에 견준다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from tests.areas.assistant.test_quiet_learning import both, note

NOW = datetime.datetime(2026, 11, 2, 3, 0, tzinfo=datetime.timezone.utc)


def test_대상이_아닌_브랜드면_같은_오류다(monkeypatch, caplog):
    answer, _log, _notes = both(
        monkeypatch, caplog, "image_brain",
        lambda module, session: module.read_images([], [], brand="NOPE", chat_id="c1", session=session, cfg=None,
                                                   now=NOW, timeout_s=1.0))
    assert answer[0] == "오류" and answer[1] == "BrainNotReady"


@pytest.mark.parametrize("refs, outcome", [
    ([], None), (["f"], None), (["f"], {"read": None, "usage": None, "reused": False}),
    (["f"], {"read": "r", "usage": None, "reused": True}), (["f"], {"read": "r", "usage": None, "reused": False}),
])
def test_미리_읽기가_센_수가_같다(monkeypatch, caplog, refs, outcome):
    def stubs(module, log):
        made = None if outcome is None else SimpleNamespace(**outcome)
        return {"read_lines": lambda *_a: [], "pending_files": lambda *_a, **_k: refs,
                "read_batch": note(log, "읽음", made), "conversation": lambda _lines: (),
                "claim_owner": lambda _name: "o", "picture_talk": lambda *_a: None}

    def run(module, session):
        result = SimpleNamespace(failed=0, reused=0, read=0)
        cfg = {"image_per_turn": 2, "image_preread_timeout_s": 30}
        done = module._one_chat(session, "c1", reader=None, cfg=cfg, now=NOW, result=result, stop=None, deps={})
        return done, result.failed, result.reused, result.read

    both(monkeypatch, caplog, "image_preread", run, stubs)


def _job(session, left):
    return SimpleNamespace(session=session, still_on=lambda: True, left=lambda: left, at=lambda: NOW, stop=None,
                           codes=(), turns=(), brand="b", chat_id="c1", cfg=None, now=NOW, client=None, turn_id=1)


@pytest.mark.parametrize("left, refused", [(0.0, False), (10_000.0, True)])
def test_시간이_모자라거나_거절되면_같게_적는다(monkeypatch, caplog, left, refused):
    def stubs(module, log):
        return {"_over_cap": lambda *_a: False, "_full_text": lambda *_a: None,
                "set_skip": lambda row, code, _at, **kwargs: log.append((row, code, sorted(kwargs.items()))),
                "read_images": note(log, "읽음", SimpleNamespace(read=None)),
                "BatchOutcome": lambda **kwargs: sorted((key, str(value)) for key, value in kwargs.items())}

    def run(module, session):
        used = [("row1", SimpleNamespace(sha256="s1"))]
        return module._call(_job(session, left), used)

    both(monkeypatch, caplog, "image_read", run, stubs)


@pytest.mark.parametrize("waited, claimed, used", [(False, False, []), (True, False, []), (True, True, [])])
def test_남이_먼저_집은_묶음의_처리가_같다(monkeypatch, caplog, waited, claimed, used):
    def stubs(module, log):
        return {"_Job": lambda *_a, **_k: SimpleNamespace(codes=("x",), at=lambda: NOW),
                "_prechecked": lambda *_a: [("ref", "row1")], "_same_batch": lambda _rows: None,
                "_wait_others": lambda *_a: waited, "claim": note(log, "집음", claimed),
                "_prepared": lambda *_a: used,
                "BatchOutcome": lambda **kwargs: sorted((key, str(value)) for key, value in kwargs.items())}

    def run(module, session):
        session.refresh = lambda row: None
        return module.read_batch(session, reader=None, brand="b", chat_id="c1", refs=(), turns=(), cfg=None,
                                 now=NOW, owner="o", deadline_s=1.0, still_on=lambda: True)

    both(monkeypatch, caplog, "image_read", run, stubs)
