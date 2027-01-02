"""상담 배우기의 드문 갈래(판정 실패 · 틀린 날짜 · 상한)를 옛 함수와 새 함수에 똑같이 태워 견준다.

돌려준 값 · 부른 차례 · 남긴 기록(단계와 글)이 같아야 한다.
"""

from __future__ import annotations

import datetime
import importlib
from types import SimpleNamespace

import pytest

from tests.areas.assistant.old_and_new import outcome, plain
from tests.support.assistant_paths import _MODULES

NOW = datetime.datetime(2026, 11, 2, 3, 0, tzinfo=datetime.timezone.utc)
TODAY = datetime.date(2026, 11, 2)


def sides(short):
    return tuple(importlib.import_module(name) for name in _MODULES[short])


def boom(exc):
    def run(*_args, **_kwargs):
        raise exc
    return run


def _shown(value):
    """준비물과 함수는 부를 때마다 새로 만들어지니 종류만 적는다."""
    if isinstance(value, SimpleNamespace) or callable(value) or type(value) is object:
        return type(value).__name__
    return plain(value)


def note(log, name, answer=None):
    def run(*args, **kwargs):
        values = tuple(plain(value) for value in args if not isinstance(value, SimpleNamespace))
        log.append((name, values, [(key, _shown(kwargs[key])) for key in sorted(kwargs)]))
        return answer
    return run


def recording_session(log, **extra):
    session = SimpleNamespace(**extra)
    for name in ("rollback", "commit"):
        setattr(session, name, lambda name=name: log.append(name))
    return session


def both(monkeypatch, caplog, short, run, stubs=None):
    """옛 모듈과 새 모듈에 같은 바꿔치기를 하고 같은 일을 시킨 결과. 둘이 같아야 돌려준다."""
    caplog.set_level("INFO")
    seen = []
    for module in sides(short):
        log: list = []
        with monkeypatch.context() as patch:
            for name, value in (stubs(module, log) if stubs else {}).items():
                patch.setattr(module, name, value)
            caplog.clear()
            answer = outcome(run, module, recording_session(log))
        seen.append((answer, log, [(one.levelno, one.getMessage()) for one in caplog.records]))
    assert seen[0] == seen[1]
    return seen[1]


# ── 부딪침 판정 · 자리 고르기 ─────────────────────────────────────────────
def _judge_stubs(*, known, fake, called):
    def stubs(module, log):
        answer = (boom(getattr(module, called)("code_x")) if called in ("BrainNotReady", "SpendCapReached",
                                                                        "BrainError")
                  else note(log, "불렀다", SimpleNamespace(response=called)))
        judge = None if fake is None else boom(module.JudgeUnavailable()) if fake == "down" else lambda *_: fake
        return {"known_text": lambda *_a, **_k: (known, 0), "pushed_judge": lambda: judge,
                "build_params": lambda **_k: {}, "call_learning": answer,
                "prompt": SimpleNamespace(answer_text=lambda response: response)}
    return stubs


@pytest.mark.parametrize("known, fake, cfg, called", [
    ("", None, None, ""), ("지식", "down", None, ""), ("지식", True, None, ""), ("지식", False, None, ""),
    ("지식", None, None, ""), ("지식", None, {}, "BrainNotReady"), ("지식", None, {}, "SpendCapReached"),
    ("지식", None, {}, "BrainError"), ("지식", None, {}, "not json"), ("지식", None, {}, "[1]"),
    ("지식", None, {}, '{"verdict": "odd"}'),
])
def test_부딪침_판정의_갈래가_같다(monkeypatch, caplog, known, fake, cfg, called):
    both(monkeypatch, caplog, "handoff_learning_judge",
         lambda module, session: module.differs_verdict(session, target_key="k", title="합성 제목", text="합성 글",
                                                        cfg=cfg, now=NOW),
         _judge_stubs(known=known, fake=fake, called=called))


@pytest.mark.parametrize("called", ["BrainNotReady", "SpendCapReached", "BrainError", "not json"])
def test_자리_고르기가_실패해도_같다(monkeypatch, caplog, called):
    def stubs(module, log):
        base = _judge_stubs(known="지식", fake=None, called=called)(module, log)
        return {"call_learning": base["call_learning"], "prompt": base["prompt"], "build_params": lambda **_k: {},
                "pushed_placer": lambda: None, "related_items": lambda *_a, **_k: [],
                "decided_lines": lambda *_a: [], "neighbour_lines": lambda *_a, **_k: [],
                "user_text": lambda _request: ""}

    both(monkeypatch, caplog, "handoff_learning_place",
         lambda module, session: module.place(session, key=None, title="합성", text="합성", cfg={}, now=NOW,
                                              vector=None), stubs)


# ── 저장해 둔 날짜 글이 틀린 때 ───────────────────────────────────────────
def _stored(value):
    return SimpleNamespace(setting_value=value, version=1)


@pytest.mark.parametrize("stamp", ["not a time", "", 7, None, "2026-11-02T02:30:00", "2026-11-02T01:00:00"])
def test_데워_둔_때가_틀려도_같다(monkeypatch, caplog, stamp):
    row = _stored({"day": "2026-11-02", "warm": {"m": stamp}})

    def run(module, session):
        session.get = lambda *_a, **_k: row
        return module.cache_wanted(session, "2026-11-02", "m", NOW, more=False)

    both(monkeypatch, caplog, "handoff_learning_cache", run)


@pytest.mark.parametrize("asked", ["틀린 날짜", "2026-11-01", "2026-09-01"])
def test_마지막으로_물은_날이_틀려도_같다(monkeypatch, caplog, asked):
    row = _stored({"asked": {"a": asked}, "held": {"b": asked, "c": "또 틀림"}})

    def run(module, session):
        session.get = lambda *_a, **_k: row
        return module.asked_days(session, TODAY)

    both(monkeypatch, caplog, "handoff_learning_orphans", run)


@pytest.mark.parametrize("asked", ["틀린 날짜", "2026-11-01"])
def test_밤에_물은_것을_고를_때_틀린_날짜는_건너뛴다(monkeypatch, caplog, asked):
    rows = [SimpleNamespace(change_id=1, item_key="a")]
    change = SimpleNamespace(id=1, op="create", created_at=datetime.datetime(2026, 10, 1))

    def run(module, session):
        link = module.link
        stored = {link.STORE_KEY: _stored({}), module.orphans.STORE_KEY: _stored({"asked": {"a": asked}})}
        session.get = lambda _model, key, **_k: stored[key]
        session.scalars = lambda _query: [change]
        return module.night_asked(session, rows, "2026-11-02")

    def stubs(module, log):
        return {"_edited": lambda _change: False, "mark": lambda row: row.item_key, "OP_CREATE": "create"}

    both(monkeypatch, caplog, "handoff_learning_day", run, stubs)


def test_적을_것이_없으면_아무것도_안_한다(monkeypatch, caplog):
    answer, log, _notes = both(monkeypatch, caplog, "handoff_learning_orphans",
                               lambda module, session: module.remember(session, [], "2026-11-02"))
    assert answer == ("답", None) and log == []


# ── 잇기 · 고쳐 쓴 답의 관문 ──────────────────────────────────────────────
@pytest.mark.parametrize("filed", [0, 10_000])
def test_잇기_상한을_넘으면_같게_센다(monkeypatch, caplog, filed):
    def stubs(module, log):
        return {"check_target": lambda *_a: (None, None), "why_reason": lambda _why: (None, "합성 까닭"),
                "auto_block": lambda *_a, **_k: None, "_file": note(log, "올림", "ask"),
                "_filed": lambda _counts: filed, "current_object": lambda _session, key: key,
                "_only_kind": lambda *_a: "related", "_bump": note(log, "셈")}

    def run(module, session):
        links = [{"kind": kind, "target": f"t{index}", "why": "w"}
                 for index, kind in enumerate([next(iter(module.lp.KINDS))] * (module.MAX_LINKS + 2))]
        common = {"auto": None, "now": NOW, "today": TODAY, "counts": {}}
        module._ai_links(session, "s", links, {}, [], **common)
        module._glyph_only(session, {"s": "원"}, {"s": {"k": True, "j": False}}, {}, {"s": []}, **common)

    _answer, log, _notes = both(monkeypatch, caplog, "handoff_learning_link", run, stubs)
    assert any("cap" in entry[1] for entry in log if entry[0] == "셈")


def test_가림_때문에_남는_것이_없으면_같게_멈춘다(monkeypatch, caplog):
    rows = [SimpleNamespace(item_key="a"), SimpleNamespace(item_key="b")]

    def stubs(module, log):
        return {"hp": SimpleNamespace(knowledge_rows=lambda _s: [], knowledge_lines=lambda _r: []),
                "onto_prompt": SimpleNamespace(knowledge_rows=lambda _s: [], knowledge_lines=lambda _r: []),
                "night_lists": lambda *_a: None,
                "lp": SimpleNamespace(source_lines=lambda _picked: ([], {"a", "b"})), "_bump": note(log, "셈")}

    def run(module, session):
        counts: dict = {}
        module._attach(session, rows, cfg={}, day="2026-11-02", now=NOW, client=None, counts=counts, hl=None)
        return counts

    answer, _log, _notes = both(monkeypatch, caplog, "handoff_learning_link", run, stubs)
    assert answer == ("답", {"items": 0})


@pytest.mark.parametrize("head", ["DIFFERS_LINE", "CLASH_HEAD", ""])
def test_엇갈림_표시를_흉내_낸_글은_같게_버린다(monkeypatch, caplog, head):
    def run(module, session):
        raw = {"op": next(iter(module.OPS)), "item_type": next(iter(module.ITEM_TYPES)), "title": "합성 제목",
               "text": (getattr(module, head) if head else "") + " 합성 글", "why": "합성 까닭"}
        return module._check(raw, {}, "")

    answer, _log, _notes = both(monkeypatch, caplog, "handoff_learning_gates", run)
    assert answer[0] == "답"


def test_기다리던_말이_사라졌으면_같게_버린다(monkeypatch, caplog):
    def stubs(module, log):
        return {"held": SimpleNamespace(held_row=note(log, "찾음", None))}

    both(monkeypatch, caplog, "handoff_learning_route",
         lambda module, session: module._repeat(session, SimpleNamespace(target="x"), None, pointed="", cfg={},
                                                client=None, card={}), stubs)


# ── 밤 배우기 · 지난 일 채우기 ────────────────────────────────────────────
@pytest.mark.parametrize("error", ["MaskLeak", "BrainError"])
def test_밤_배우기를_부르다_멈춘_까닭이_같다(monkeypatch, caplog, error):
    def stubs(module, log):
        exc = module.MaskLeak({"phone": 1}) if error == "MaskLeak" else module.BrainError("code_x")
        return {"_blocks": lambda *_a: ([{"chat_id": "c1", "turn_id": 1}], [], []), "_propose": boom(exc),
                "mark_used": note(log, "썼다")}

    def run(module, session):
        counts: dict = {}
        module._run(session, [], {}, cfg={}, now=NOW, client=None, counts=counts, tier="easy")
        return counts

    answer, log, _notes = both(monkeypatch, caplog, "handoff_learning", run, stubs)
    assert log == ["rollback"] and answer[1]["halted"] in ("mask_leak", "code_x")


@pytest.mark.parametrize("wrong", [{"only": "x"}, {"limit": 0}, {"max_ask": -1}, {"max_per_day": -1},
                                   {"only": "x", "limit": 0, "max_ask": -1, "max_per_day": -1}])
def test_지난_일_채우기의_틀린_값은_같게_거절한다(monkeypatch, caplog, wrong):
    answer, _log, _notes = both(monkeypatch, caplog, "handoff_learning_backfill",
                                lambda module, session: module.run_backfill(session, [], now=NOW, **wrong))
    assert answer[0] == "오류" and answer[1] == "BrainShapeError"
