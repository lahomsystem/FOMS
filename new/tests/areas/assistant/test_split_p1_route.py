"""넘긴 상담에서 배운 안을 넣는 함수(``file_proposals``)가 옛것과 새것에서 같은 답 · 같은 저장 · 같은 차례인지 견준다."""

from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest
import requests

from db import db_session
from foms.areas.assistant.service.handoff_learning import gates as new_gates
from foms.areas.assistant.service.handoff_learning import place as new_place
from foms.areas.assistant.service.handoff_learning import route as new_route
from foms.services.brain.ai_gates import judge_source
from foms.services.brain.apply import AutoLearn
from foms.services.brain.errors import BrainGateError
from foms.services.cs_agent import (
    handoff_learning_gates as old_gates,
)
from foms.services.cs_agent import (
    handoff_learning_place as old_place,
)
from foms.services.cs_agent import (
    handoff_learning_route as old_route,
)
from tests.areas.assistant.old_and_new import outcome, plain
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import NOW, ask, handed
from tests.domains.test_cs_learn_everything import SAID, TARGET, differs
from tests.support.brain_support import no_conflict
from tests.support.cs_agent_fakes import FakePlacer, clash_placer, keys  # noqa: F401 — fixture

SIDES = [(old_route, old_place), (new_route, new_place)]
CASES = [
    {"turn_id": 1, "chat_id": "uc-1", "reply": "합성 답 하나", "reason": "unsure", "staff": "mgr-1"},
    {"turn_id": 2, "chat_id": "uc-2", "reply": None, "reason": "complaint", "staff": "mgr-2"},
    {"turn_id": 3, "chat_id": "uc-2", "reply": "합성 답 셋", "reason": "합성 모르는 까닭", "staff": None},
]


@pytest.fixture(autouse=True)
def closed_network(monkeypatch):
    """바깥 요청이 하나라도 있으면 시험이 넘어진다."""
    def refuse(*args, **_kwargs):
        pytest.fail(f"바깥으로 나가려 했다: {args[-1:]}")
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)


# ── 부르는 차례와 넘기는 값 ─────────────────────────────────────────────
class Script:
    """안마다 적어 둔 답을 내면서, 불린 차례와 받은 값을 모두 적는다."""

    def __init__(self, route, monkeypatch):
        self.route, self.events, self.item = route, [], {}
        answers = {
            "seen_proposals": lambda *_a: [("rejected", "k", "앞 안", "앞 글")],
            "_fix_text": lambda *_a: self.item.get("fix", (None, [], 1)),
            "_duplicate": lambda *_a: self.item.get("dup"),
            "owner_decided": lambda *_a: self.item.get("owner", False),
            "_filer": lambda *_a, **_k: self.made("filer"),
            "_placed": lambda *_a, **_k: self.placed(),
            "_try_card": lambda *_a, **_k: self.item.get("card", "conflict_card"),
            "auto_unless_owner": lambda _s, _c, auto: (None, True) if self.item.get("held_back") else (auto, False),
            "after_filed": lambda *_a, **_k: self.extra(),
            "_embed_applied": lambda *_a: None,
        }
        for name, answer in answers.items():
            monkeypatch.setattr(route, name, self.noted(name, answer))
        monkeypatch.setattr(route, "_check", self.check)
        monkeypatch.setattr(route, "held", SimpleNamespace(expire=self.noted("expire", lambda *_a: None)))
        self.commit = self.noted("commit", lambda: None)
        self.rollback = self.noted("rollback", lambda: None)

    def noted(self, name, answer):
        def call(*args, **kwargs):
            shown = ["세션" if arg is self else plain(arg) for arg in args]
            self.events.append((name, shown, plain(kwargs)))
            return answer(*args, **kwargs)
        return call

    def check(self, item, by_id, known):
        self.item = item
        self.events.append(("check", item["title"], sorted(by_id), known))
        if item.get("check"):
            return item["check"], None, None, None, []
        return None, item["title"], item["text"], "합성 까닭 " * item.get("long", 1), item.get("ids", [1, 2, 3])

    def made(self, kind):
        """넣는 함수 — ``fail`` 이면 제안 길 관문이 막고, ``None`` 이면 넣을 것이 없다."""
        code, make = self.item.get(kind, (None, "ok"))
        if make is None:
            return code, None

        def run():
            self.events.append(("make", kind))
            if make == "fail":
                raise BrainGateError(["numbers"])
            return SimpleNamespace(item_key=f"{kind}/{self.item['title']}")
        return code, run

    def placed(self):
        code, make = self.made("place")
        return code, make, self.item.get("same", [5, 3]), self.item.get("done", "placed_new"), self.item.get("waited")

    def extra(self):
        if self.item.get("extra") == "fail":
            raise BrainGateError(["mask"])
        return self.item.get("extra")


def both(monkeypatch, raw, **fields):
    """두 쪽을 같은 자료로 돌린 결과(답 · 센 차례 · 불린 차례)."""
    out = []
    for route, _place in SIDES:
        with monkeypatch.context() as patch:
            script = Script(route, patch)
            given = {"now": NOW, "known": "아는 글", "approved": ("승인 글",), "auto": "바로", "cfg": "설정", "client": "모델"}
            answer = outcome(route.file_proposals, script, raw, CASES, **{**given, **fields})
            order = list(answer[1]) if answer[0] == "답" else None
            out.append((answer, order, script.events))
    return out


def item(title="합성 안", op="create", **fields):
    return {"op": op, "title": title, "text": f"{title} 글", "key": " lahom/a ", **fields}


FIXES = [{"fix": (None, [7], 1)}, {"fix": ("고친 글", [7, 3], 2)}, {"fix": ("고친 글", [7], 2), "owner": True},
         {"fix": ("고친 글", [7], 2), "dup": "rejected_before"}, {"fix": ("고친 글", [7], 2), "dup": "open_proposal"},
         {"fix": ("고친 글", [7], 2), "filer": ("same", None)}, {"fix": ("고친 글", [7], 2), "filer": ("target", None)},
         {"fix": ("고친 글", [7], 2), "filer": (None, "fail")}]
STORED = [{}, {"place": (None, "fail")}, {"place": ("held", None)}, {"place": ("conflict_card", None)}]
AFTER = [{"extra": None}, {"extra": "applied"}, {"extra": "auto_blocked"}, {"extra": "fail"},
         {"extra": "applied", "done": None}, {"extra": "applied", "held_back": True, "waited": 9}]
WAYS = [("create", {}), *(("differs", fix) for fix in FIXES)]


@pytest.mark.parametrize("op, fix", WAYS, ids=[f"{op}{n}" for n, (op, _fix) in enumerate(WAYS)])
def test_every_way_through_makes_the_same_calls_and_counts(monkeypatch, op, fix):
    for number, (stored, after) in enumerate(itertools.product(STORED, AFTER)):
        way = {**fix, **stored, **after}
        raw = [item("합성 가", op, **way), item("합성 나", **after)]  # 뒤 안은 앞 안을 겹침으로 보는지 드러낸다
        old, new = both(monkeypatch, raw)
        assert old[0][0] == "답" and old == new, (number, way)


@pytest.mark.parametrize("raw, fields", [
    ([], {}),
    ([item(check="form"), item(check="mask"), item()], {}),
    ([item(f"합성 {n}") for n in range(31)] + [item("막힌 안", check="form")], {}),  # 서른 개를 넣으면 더 넣지 않는다
    ([item(f"합성 {n}", check="form") for n in range(59)] + [item("예순째"), item("예순한째")], {}),
    ([item(ids=[1])], {"auto": None, "cfg": None, "client": None}),
    ([item(ids=[2], long=200), item(op="differs", long=200, fix=("고친 글", [], 2))], {}),
    ([item(op="differs", key=None, fix=("고친 글", [], 2)), item(op="differs", key=3, filer=(None, "fail"), fix=("글", [], 2))], {}),
    ([item(op="differs", key="  ", filer=(None, "fail"), fix=("글", [], 2), card="open_proposal")], {}),
    ([item(op="differs", owner=True, held_back=True, fix=("글", [], 2)), item(held_back=True)], {}),  # 한 안은 한 번만 센다
    ([item(ids=[99])], {}),  # 보내지 않은 차례 — 두 쪽이 똑같은 오류를 낸다
], ids=["빈 목록", "관문", "상한", "예순 개까지", "꺼진 설정", "긴 까닭", "열쇠 꼴", "빈 열쇠", "관리자 몫", "없는 차례"])
def test_edges_are_the_same(monkeypatch, raw, fields):
    old, new = both(monkeypatch, raw, **fields)
    assert old == new


# ── 진짜 표에 저장된 것 ────────────────────────────────────────────────
def two_said():
    return [handed("uc-5", reply=SAID), handed("uc-6", reply=SAID)]


def mixed(ids):
    """새 지식 · 같은 말 되풀이 · 한 상담뿐인 말 · 꼴 틀림 · 보내지 않은 근거."""
    return [ask(ids), ask(ids), ask(ids[:1], title="합성 손잡이", text="합성 손잡이는 안쪽에 단다"), ask(ids, title=""), ask([999])]


REAL = {
    "섞인 안": (mixed, FakePlacer),
    "바로 고침": (lambda ids: [differs(ids), differs(ids)], FakePlacer),
    "막힌 고침은 카드로": (lambda ids: [differs(ids, fixed_text="합성 선반 깊이는 437mm 입니다")], FakePlacer),
    "엇갈림 카드": (lambda ids: [differs(ids[:1]), differs(ids[:1])], lambda: clash_placer(TARGET)),
    "더함": (lambda ids: [differs(ids, fixed_text="")],
           lambda: FakePlacer({"verdict": "adds", "target": TARGET, "added": "합성 받침은 두 줄로 넣는다"})),
    "판정 못 함": (mixed, lambda: FakePlacer(down=True)),
}


@pytest.mark.parametrize("auto", [True, False])
@pytest.mark.parametrize("name", REAL)
def test_the_same_rows_are_saved(channel, name, auto):  # noqa: F811
    make_raw, placer = REAL[name]
    saved = []
    for route, place in SIDES:
        owner = start_over()
        ids = two_said()
        sent = [{"turn_id": i, "chat_id": chat, "reply": SAID, "reason": "unsure", "staff": "mgr-1"}
                for i, chat in zip(ids, ("uc-5", "uc-6"))]
        with judge_source(no_conflict), place.placer_source(placer()):
            counts = route.file_proposals(db_session, make_raw(ids), sent, now=NOW, known=SAID, approved=(),
                                          auto=AutoLearn(owner.id) if auto else None)
        saved.append((list(counts.items()), saved_rows()))
    assert saved[0] == saved[1]
    assert name == "판정 못 함" or "brain_changes" in saved[0][1]


# ── 근거 차례 관문 ────────────────────────────────────────────────────
@pytest.mark.parametrize("ids", [None, [], (1, 2), "1", [True], [1, "2"], [1.0], [2, 1, 2], [3], [1, 99], [99]])
def test_evidence_turns_are_read_the_same(ids):
    raw = {} if ids is None else {"evidence_turn_ids": ids}
    by_id = {case["turn_id"]: case for case in CASES}
    assert outcome(old_gates._evidence, raw, by_id) == outcome(new_gates._evidence, raw, by_id)


def test_evidence_still_counts_customers_not_turns(monkeypatch):
    by_id = {case["turn_id"]: case for case in CASES}
    for gates in (old_gates, new_gates):
        monkeypatch.setattr(gates, "EVIDENCE_MIN_CHATS", 2)
        assert gates._evidence({"evidence_turn_ids": [3, 2]}, by_id) == []
        assert gates._evidence({"evidence_turn_ids": [3, 1]}, by_id) == [1, 3]
