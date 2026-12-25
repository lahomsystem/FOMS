"""넘긴 상담에서 배운 온톨로지 안을 넣는 함수(``file_ontology``)가 옛것과 새것에서 같은 답 · 같은 저장 · 같은 차례인지 견준다."""

from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest
import requests

from db import db_session
from foms.areas.assistant.service.handoff_learning import onto as new_onto
from foms.services.brain.ai_gates import judge_source
from foms.services.brain.apply import AutoLearn
from foms.services.brain.errors import BrainGateError
from foms.services.cs_agent import handoff_learning_onto as old_onto
from tests.areas.assistant.old_and_new import outcome, plain
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import NOW
from tests.support.brain_support import create, no_conflict
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture

SIDES = [old_onto, new_onto]
CASES = [{"turn_id": n, "chat_id": chat, "reply": "합성 답", "reason": "unsure", "staff": staff}
         for n, chat, staff in ((1, "uc-1", "mgr-1"), (2, "uc-2", None), (3, "uc-2", "mgr-2"))]


@pytest.fixture(autouse=True)
def closed_network(monkeypatch):
    """바깥 요청이 하나라도 있으면 시험이 넘어진다."""
    def refuse(*args, **_kwargs):
        pytest.fail(f"바깥으로 나가려 했다: {args[-1:]}")
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)


def idea(**fields):
    base = {"kind": "new_situation", "key": "", "target_key": "", "name": "합성 상판 두께 문의",
            "text": "손님이 상판 두께를 물으면 규격을 안내한다", "aliases": [], "why": "합성 — 두 손님이 같은 것을 물었다",
            "evidence_turn_ids": [3, 1, 2]}
    return {**base, **fields}


class Script:
    """안마다 적어 둔 답을 내면서, 불린 차례와 받은 값을 모두 적는다(관문 둘은 진짜로 돈다)."""

    def __init__(self, onto, monkeypatch):
        self.events, self.commits = [], 0
        photo = SimpleNamespace(_line=self.noted("line", onto.photo_learning._line), MAX_WHY=onto.photo_learning.MAX_WHY,
                                _clean=self.noted("clean", onto.photo_learning._clean), _filer=self.noted("filer", self.filer))
        monkeypatch.setattr(onto, "photo_learning", photo)
        monkeypatch.setattr(onto, "current_object", self.noted("current", self.current))
        monkeypatch.setattr(onto, "apply_now", self.noted("apply", lambda _s, change, _auto, _now: change.get("applied")))
        self.rollback = self.noted("rollback", lambda: None)

    def noted(self, name, answer):
        def call(*args, **kwargs):
            shown = ["세션" if arg is self else plain(arg) for arg in args]
            self.events.append((name, shown, plain(kwargs)))
            return answer(*args, **kwargs)
        return call

    def commit(self):
        self.commits += 1
        self.events.append("commit")
        if self.item.get("commit_fails") == self.commits:
            raise BrainGateError(["links"])

    def current(self, _session, key):
        return {"lahom/a": SimpleNamespace(brand="LAHOM"), "common/a": SimpleNamespace(brand="COMMON")}.get(key)

    def filer(self, _session, item, **_kwargs):
        self.item, self.commits = item, 0
        if item.get("blocked"):
            return item["blocked"], None

        def make():
            self.events.append("make")
            if item.get("make_fails"):
                raise BrainGateError(["mask", "conflict"])
            return item
        return None, make


def both(monkeypatch, raw, **fields):
    """두 쪽을 같은 자료로 돌린 결과(답 · 센 차례 · 불린 차례)."""
    out = []
    for onto in SIDES:
        with monkeypatch.context() as patch:
            script = Script(onto, patch)
            answer = outcome(onto.file_ontology, script, raw, CASES, **{"now": NOW, "known": "18", "auto": "바로", **fields})
            out.append((answer, list(answer[1]) if answer[0] == "답" else None, script.events))
    return out


BLOCKS = [{}, {"why": ""}, {"why": "합성 전화 010-0000-0000"}, {"text": "합성 보증 37개월"}, {"aliases": ["합성 37"]},
          {"aliases": None}, {"evidence_turn_ids": [99]}, {"evidence_turn_ids": []}, {"evidence_turn_ids": [True]},
          {"evidence_turn_ids": [2, 3]}, {"why": "합성 " * 100}, {"why": "", "text": "합성 37", "evidence_turn_ids": []}]
TARGETS = [{}, *({"kind": "update", "key": key} for key in ("lahom/a", "common/a", "lahom/none", "", None)),
           {"kind": "alias", "key": "common/a"}]
STORED = [{}, {"applied": "auto_blocked"}, {"blocked": "same"}, {"make_fails": True}, {"commit_fails": 1}, {"commit_fails": 2}]


@pytest.mark.parametrize("auto", ["바로", None])
def test_every_way_through_makes_the_same_calls_and_counts(monkeypatch, auto):
    for block, target, stored in itertools.product(BLOCKS, TARGETS, STORED):
        way = {**block, **target, **stored}
        old, new = both(monkeypatch, [idea(**way), idea()], auto=auto)
        assert old[0][0] == "답" and old == new, way


@pytest.mark.parametrize("raw", [
    [],
    [idea() for _ in range(20)] + [idea(kind="update", key="common/a"), idea(why=""), idea(evidence_turn_ids=[])],
    [idea(why="") for _ in range(39)] + [idea(name="마흔째"), idea(name="마흔한째")],
    [idea(aliases=3)],  # 꼴이 틀린 답 — 두 쪽이 똑같은 오류를 낸다
    [idea(why="", aliases=3)],
], ids=["빈 목록", "스무 개까지 넣는다", "마흔 개까지 본다", "틀린 꼴", "까닭도 없는 틀린 꼴"])
def test_edges_are_the_same(monkeypatch, raw):
    old, new = both(monkeypatch, raw)
    assert old == new


@pytest.mark.parametrize("on", [True, False])
def test_the_same_rows_are_saved(channel, on):  # noqa: F811
    raw = [idea(), idea(), idea(kind="alias", key="common/door-hinged", name="", text="", aliases=["합성 문짝"]),
           idea(kind="update", key="common/door-hinged"), idea(kind="update", key="lahom/none"),
           idea(kind="new_build_rule", name="합성 만드는 규칙", text="합성 상판은 이어 붙이지 않는다"),
           idea(text="합성 보증 37개월"), idea(evidence_turn_ids=[99])]
    saved = []
    for onto in SIDES:
        owner = start_over()
        create(db_session, owner, "common/door-hinged", item_type="product_line", layer="common", brand="COMMON",
               name="합성 여닫이")
        db_session.commit()
        with judge_source(no_conflict):
            counts = onto.file_ontology(db_session, raw, CASES, now=NOW, known="합성", auto=AutoLearn(owner.id) if on else None)
        saved.append((list(counts.items()), saved_rows()))
    assert saved[0] == saved[1]
    assert saved[0][0][0][1] >= 2 and "brain_changes" in saved[0][1]
