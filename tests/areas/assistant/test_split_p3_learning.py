"""넘긴 상담 배우기에서 나눈 함수(대화 재료 · 한 바퀴 · 사진 번호 · 카드 다시 가르기)가 옛것과 같은지 견준다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import requests

from db import db_session
from foms.areas.assistant.service.handoff_learning import (
    gates as new_gates,
)
from foms.areas.assistant.service.handoff_learning import (
    photos as new_photos,
)
from foms.areas.assistant.service.handoff_learning import (
    place as new_place,
)
from foms.areas.assistant.service.handoff_learning import (
    resort as new_resort,
)
from foms.areas.assistant.service.handoff_learning import (
    run as new_run,
)
from foms.services.brain.ai_gates import judge_source
from foms.services.brain.errors import BrainGateError
from foms.services.cs_agent import (
    handoff_learning as old_run,
)
from foms.services.cs_agent import (
    handoff_learning_gates as old_gates,
)
from foms.services.cs_agent import (
    handoff_learning_photos as old_photos,
)
from foms.services.cs_agent import (
    handoff_learning_place as old_place,
)
from foms.services.cs_agent import (
    handoff_learning_resort as old_resort,
)
from tests.areas.assistant.old_and_new import outcome, plain
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import NOW, handed, on
from tests.support.brain_support import no_conflict
from tests.support.cs_agent_fakes import FakePlacer, clash_placer, keys, naive  # noqa: F401 — keys 는 fixture


@pytest.fixture(autouse=True)
def closed_network(monkeypatch):
    """바깥 요청이 하나라도 있으면 시험이 넘어진다."""
    def refuse(*args, **_kwargs):
        pytest.fail(f"바깥으로 나가려 했다: {args[-1:]}")
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)


class Recorder:
    """세션 노릇을 하면서, 바꿔 끼운 함수가 불린 차례와 받은 값을 적는다."""

    def __init__(self):
        self.events = []

    def noted(self, name, answer=lambda *_a, **_k: None):
        def call(*args, **kwargs):
            shown = ["세션" if arg is self else plain(arg) for arg in args]
            self.events.append((name, shown, plain({k: v for k, v in kwargs.items() if k != "host"})))
            return answer(*args, **kwargs)
        return call

    def patch(self, monkeypatch, module, answers):
        for name, answer in answers.items():
            monkeypatch.setattr(module, name, self.noted(name, answer))

    def commit(self):
        self.events.append("commit")

    def rollback(self):
        self.events.append("rollback")


def both(monkeypatch, modules, one):
    """옛 모듈과 새 모듈로 한 번씩 돌린 결과가 같은지 보고, 그 결과를 돌려준다."""
    results = []
    for module in modules:
        with monkeypatch.context() as patch:
            results.append(one(module, patch))
    assert results[0] == results[1]
    return results[1]


# ── 대화 재료 ───────────────────────────────────────────────────────────
def _case(turn_id, chat, anchor):
    return {"turn_id": turn_id, "chat_id": chat, "anchor": anchor}


def _talk(size, count=3):
    return SimpleNamespace(turns=tuple(("user", chr(ord("가") + i) * size) for i in range(count)),
                           ids=tuple(f"m{i}" for i in range(count)), more=False)


THREE = [_case(1, "uc-1", "m0"), _case(2, "uc-2", None), _case(3, "uc-1", "m0"), _case(4, "uc-1", "없는 글"), _case(5, None, "m1")]


@pytest.mark.parametrize("whole", ["전체 글", None, ""])
@pytest.mark.parametrize("window", ["둘레 글", None])
@pytest.mark.parametrize("photos", [None, {}, {"uc-1": {"m0": ["사진 줄"], "m2": ["다른 줄"]}}])
@pytest.mark.parametrize("sizes", [(10, 10), (11, 10), (10, None), (2000, 9), (None, None)])
def test_talks_are_the_same(monkeypatch, sizes, photos, window, whole):
    """한도(30자)에 꼭 맞음 · 넘침 · 못 읽음 · 전체 글을 못 폄을 모두 지난다."""
    talks = {chat: _talk(size) for chat, size in zip(("uc-1", "uc-2"), sizes) if size}

    def one(module, patch):
        seen = Recorder()
        seen.patch(patch, module, {
            "talk_on": lambda cfg: cfg["on"], "case_limit": lambda _cfg, _chats: 30,
            "read_talk": lambda _r, _b, chat, _c: talks.get(chat), "talk_text": lambda *_a, **_k: whole,
            "talk_window": lambda _t, anchor, *_a: window and f"{window} {anchor}"})
        got = module._talks("읽기", {"on": True}, THREE, photos)
        return list(got.items()), seen.events, photos
    got, events, _ = both(monkeypatch, (old_run, new_run), one)
    if sizes == (10, 10) and whole:
        assert got[:3] == [(1, {"talk": whole, "whole": True}), (3, {"talk_ref": 1}), (4, {"talk_ref": 1})]
    assert [event[1][2] for event in events if event[0] == "read_talk"] == ["uc-1", "uc-2"]


@pytest.mark.parametrize("limit", [900, 6000, 30_000])
def test_a_long_talk_is_shared_out_the_same(monkeypatch, limit):
    """진짜 글 펴기로도 같다. 사례가 많아 몫이 바닥값에 걸리는 때와 걸리지 않는 때를 함께 본다."""
    def one(module, patch):
        patch.setattr(module, "talk_on", lambda _cfg: True)
        patch.setattr(module, "case_limit", lambda *_a: limit)
        patch.setattr(module, "read_talk", lambda *_a: _talk(300, 40))
        cases = [_case(i, "uc-1", f"m{i * 9}") for i in range(4)]
        return module._talks("읽기", {}, cases, {"uc-1": {"m9": ["▶ 사진 1 (손님) 합성"]}})
    assert len(both(monkeypatch, (old_run, new_run), one)) == 4


@pytest.mark.parametrize("on_, reader, cases", [(False, "읽기", THREE), (True, None, THREE), (True, "읽기", [])])
def test_no_talk_is_read_the_same(monkeypatch, on_, reader, cases):
    def one(module, patch):
        patch.setattr(module, "talk_on", lambda _cfg: on_)
        patch.setattr(module, "read_talk", lambda *_a: pytest.fail("읽지 않아야 한다"))
        return module._talks(reader, {}, cases)
    assert both(monkeypatch, (old_run, new_run), one) == {}


# ── 한 바퀴 ─────────────────────────────────────────────────────────────
def _night(module, patch, *, pool, halted, shrink, cap=20, window=True, off=None, claimed=True, boom=False):
    seen = Recorder()
    seen.get = seen.noted("get", lambda *_a, **_k: None)

    def run_cases(_session, _cases, _talks, *, counts, **_kwargs):
        counts.update(halted=halted, sent=1, filed=2, blocked={"합성": 1})
        if boom:
            raise RuntimeError("합성 오류")
    seen.patch(patch, module, {
        "in_window": lambda _now: window, "off_reason": lambda *_a: (off, {"cases": cap}), "claim_day": lambda *_a: claimed,
        "attach_night": lambda *_a, **_k: {"linked": 3}, "fresh_policy": lambda *_a: None,
        "collect_cases": lambda *_a, **_k: [_case(i, f"uc-{i % 3}" if i else None, None) for i in range(pool)],
        "_photo_marks": lambda *_a: {},
        "pick_batch": lambda cases, _p, most: ("쉬움", cases[:most]), "_cap": lambda cfg: cfg["cases"],
        "more_in_tier": lambda *_a: True,
        "batch_photos": lambda *_a, **_k: SimpleNamespace(reader="겉옷", marks={"uc-1": {}}),
        "_talks": lambda *_a: {1: {}}, "_run": run_cases, "close_day": lambda *_a: None, "release": lambda *_a: None,
        "mark_used": lambda *_a: None, "_shrink": lambda *_a, **_k: None})
    patch.setattr(module, "_doc", lambda _row: {"shrink": shrink})  # 설정을 읽은 것은 get 이 적는다
    patch.setattr(module, "logger", SimpleNamespace(info=seen.noted("info")))
    got = outcome(module.run_handoff_learning, seen, now=NOW, client="두뇌", reader="읽기")
    hidden = [event if event[0] != "_run" else ("_run", event[1], sorted(event[2])) for event in seen.events]
    return got, repr(hidden).replace("foms.services.cs_agent", "").replace(str(id(seen)), "")


@pytest.mark.parametrize("halted", [None, "incomplete", "timeout", "mask_leak", "too_few_customers", "합성 오류"])
@pytest.mark.parametrize("shrink", [0, 1, 2])
@pytest.mark.parametrize("pool", [0, 1, 2, 7])
def test_the_end_of_a_night_is_the_same(monkeypatch, pool, shrink, halted):
    (kind, fields), events = both(monkeypatch, (old_run, new_run),
                                  lambda module, patch: _night(module, patch, pool=pool, halted=halted, shrink=shrink))
    assert (kind, fields["linked"], fields["halted"]) == ("답", 3, halted)
    cut = halted in ("incomplete", "timeout")
    assert ("'close_day'" in events) is (pool == 0 or (halted is not None and not cut))
    assert ("'_shrink'" in events) is (cut or (shrink > 0 and halted is None))
    assert ("skipped_case" in fields) is (cut and max(1, pool >> shrink) == 1 and pool > 0)


@pytest.mark.parametrize("how", [{"window": False}, {"off": "panel_off"}, {"claimed": False}, {"boom": True}, {"cap": 1}])
def test_a_night_that_stops_early_is_the_same(monkeypatch, how):
    both(monkeypatch, (old_run, new_run), lambda module, patch: _night(module, patch, pool=3, halted=None, shrink=0, **how))


# ── 사진 번호 ───────────────────────────────────────────────────────────
#: 사진마다 (상담, 글 id, 직원 그림인가, 지문, 실었나, 설명)
PICTURES = {
    "실은 사진과 설명": [("uc-1", "m0", False, "가", True, "합성 도면"), ("uc-1", "m1", True, "나", True, None)],
    "같은 그림 되풀이": [("uc-1", "m0", True, "가", True, None), ("uc-1", "m0", True, "가", False, None),
                    ("uc-2", "m5", False, "가", False, "합성 도면"), ("uc-2", "m6", False, "나", True, None)],
    "못 실은 사진 섞임": [("uc-1", "m0", False, "", False, "합성 하나"), ("uc-1", "m1", False, "", False, None),
                     ("uc-1", "m2", False, "가", True, "합성 둘"), ("uc-1", "m3", True, "", False, None)],
    "줄이 하나도 없음": [("uc-1", "m0", False, "", False, None)],
    "사진 없음": [],
}


@pytest.mark.parametrize("rows", [{}, {("uc-1", "m0", 0): "이미 본 줄", ("uc-1", "m9", 0): "표에만 있는 줄", ("uc-1", "m8", 1): None,
                                       ("uc-2", "m0", 0): "다른 상담 줄", ("uc-3", "m0", 0): "묶음 밖 줄"}])
@pytest.mark.parametrize("pictures", PICTURES.values(), ids=PICTURES)
def test_picture_numbers_are_the_same(monkeypatch, pictures, rows):
    def one(module, patch):
        seen = Recorder()
        seen.patch(patch, module, {"row_summary": lambda row, _most: SimpleNamespace(text=row) if row else None})
        by_chat = {"uc-1": [], "uc-2": []}
        for chat, message, staff, sha, loaded, about in pictures:
            ref = SimpleNamespace(message_id=message, file_index=0)
            by_chat[chat].append(module._Pic(chat, ref, staff, (0, message, 0), about, f"준비 {sha}" if loaded else None, sha))
        marks, items = module._number(by_chat, rows)
        return [(chat, list(lines.items())) for chat, lines in marks.items()], list(items.items()), seen.events
    marks, items, _events = both(monkeypatch, (old_photos, new_photos), one)
    assert len(items) == len({picture[3] for picture in pictures if picture[4]})
    assert bool(marks) is bool(rows or any(picture[3] or picture[5] for picture in pictures))


# ── 카드 하나 ───────────────────────────────────────────────────────────
TARGET = "lahom/shelf-depth"
BODY = "합성 지금 글 끝에 한 문장을 더 안내한다"
EVIDENCE = ["case:1", "staff:mgr-1", "about:lahom/x", "link:uses:lahom/y", "link_to:applies_to:lahom/z", 7]
OPEN = {"status": "open", "text": BODY}
WAITS = ("held", None, (), "placed_added", False)


def _made(merged=(), code=None):
    return code, "ok", merged, "placed_new", True


#: 이름 → 갈래를 정하는 값(적지 않은 것은 '두 상담에서 나온 새 말을 넣음')
FLOWS = {
    "카드 없음": {"change": None},
    "이미 닫힘": {"change": {**OPEN, "status": "expired"}},
    "판정자가 만든 카드": {"change": {**OPEN, "text": f"{new_resort.CLASH_HEAD} 합성"}},
    "글이 빈 카드": {"change": {**OPEN, "text": None}},
    "지식 없음": {"target": None},
    "꺼진 지식": {"target": ("retired", "합성 지금 글")},
    "빈 지식 글": {"target": ("active", "")},
    "다른 지식 글": {"target": ("active", "아주 다른 글")},
    "겹침": {"dup": "same"},
    "근거 없음": {"turns": ([], {}, set())},
    "판정 못 함": {"verdict": "unavailable"},
    "부딪침": {"verdict": "contradicts"},
    "다른 지식과 부딪침": {"verdict": "contradicts", "at": "lahom/other"},
    "같음": {"verdict": "same", "placed": ("same", None, (), "", False)},
    "이미 정함": {"verdict": "decided", "placed": ("decided_before", None, (), "", False)},
    "규칙 아님": {"verdict": "not_rule", "placed": ("not_rule", None, (), "", False)},
    "놓을 곳 모름": {"placed": ("place_unknown", None, (), "", False)},
    "까닭 없이 안 넣음": {"placed": (None, None, (), "", False)},
    "기다림": {"placed": WAITS},
    "다시 묻기 실패": {"verdict": "same", "placed": ("place_unavailable", None, (), "", False)},
    "되풀이 줄 없음": {"verdict": "repeat", "waiting": [None]},
    "되풀이 기다림": {"verdict": "repeat", "waiting": ["줄"], "placed": WAITS},
    "되풀이 뒤 사라짐": {"verdict": "repeat", "waiting": ["줄", None], "placed": ("conflict_card", None, (), "", False)},
    "되풀이 뒤 남음": {"verdict": "repeat", "waiting": ["줄", "줄"], "placed": ("conflict_card", None, (), "", False)},
    "되풀이로 넣음": {"verdict": "repeat", "waiting": ["줄", None], "placed": _made((5,))},
    "넣음": {},
    "넣으며 카드도 합침": {"placed": _made((5,))},
    "합쳤지만 반영 안 됨": {"placed": _made((5,)), "extra": "open"},
    "반영 안 됨": {"extra": "open"},
    "제안 길이 막음": {"placed": (None, "fail", (), "placed_new", False)},
}


def _one_card(module, patch, flow, title="합성 이름"):
    seen, waiting = Recorder(), iter(flow.get("waiting", []))
    status, text = flow.get("target", ("active", "합성 지금 글")) or (None, None)
    raw = flow.get("change", OPEN)
    change = raw and SimpleNamespace(status=raw["status"], fields={
        "text": {"after": raw["text"]}, "payload": {"after": {"pref_label": title}}})
    verdict = SimpleNamespace(verdict=flow.get("verdict", "new"), target=flow.get("at", TARGET))
    code, make, *rest = flow.get("placed", _made())

    def run_make():
        seen.events.append("make")
        if make == "fail":
            raise BrainGateError(["numbers"])
        return "넣은 안"

    def placed(*_a, **_k):
        return (code, make and run_make, *rest)
    seen.patch(patch, module, {
        "current_object": lambda *_a: status and SimpleNamespace(status=status, text=text),
        "_duplicate": lambda *_a: flow.get("dup"),
        "_turns": lambda *_a: flow.get("turns", ([1, 2], {"uc-1": ["답 하나", "답 둘"], "uc-2": [""]}, {"나", "가"})),
        "learned_vector": lambda *_a, **_k: [0.5], "place": lambda *_a, **_k: verdict, "_settle": placed, "_repeat": placed,
        "_mark": lambda *_a: None, "close_cards": lambda *_a: None, "after_filed": lambda *_a, **_k: flow.get("extra", "applied")})
    patch.setattr(module, "held", SimpleNamespace(near=seen.noted("near", lambda *_a, **_k: ["기다리는 말"]),
                                                  held_row=seen.noted("held_row", lambda *_a: next(waiting))))
    seen.get = seen.noted("get", lambda *_a, **_k: change)
    ctx = {"now": NOW, "auto": "바로 반영", "cfg": {"가": 1}, "known": "합성 지식", "approved": ["합성 승인"], "seen": [("open", "k", "", "")]}
    return outcome(module._one, seen, (5, "카드 열쇠", TARGET, BODY, EVIDENCE), ctx), [
        event if isinstance(event, str) else (event[0], repr(event[1:]).replace(repr(change), "카드")) for event in seen.events]


@pytest.mark.parametrize("flow", FLOWS.values(), ids=FLOWS)
def test_one_card_takes_the_same_steps(monkeypatch, flow):
    both(monkeypatch, (old_resort, new_resort), lambda module, patch: _one_card(module, patch, flow))


def test_every_ending_of_a_card_is_reached(monkeypatch):
    """갈래 표가 끝나는 코드를 빠짐없이 지나는지 본다."""
    ends = set()
    for flow in FLOWS.values():
        with monkeypatch.context() as patch:
            ends.add(_one_card(new_resort, patch, flow)[0][1])
    assert ends >= {"merged", "kept", "target", "same", "evidence", "unavailable", "marked", "clash_elsewhere", "place_unknown",
                    "decided_before", "not_rule", "held", "conflict_card", "placed_new", "placed_new_open"}


# ── 진짜 표에 남는 것 ─────────────────────────────────────────────────────
ADDED = "선반 받침은 두 줄로 넣는다"
SAID = "합성 직원 답 — 선반 깊이는 350mm 이고 받침은 두 줄로 넣어 드려요"
ADDS = {"verdict": "adds", "target": TARGET, "added": ADDED}
SAVED = {
    "한 상담은 기다림": (("uc-5",), lambda: FakePlacer(ADDS)),
    "두 상담은 바로 반영": (("uc-5", "uc-6"), lambda: FakePlacer(ADDS)),
    "새 지식": (("uc-5", "uc-6"), FakePlacer),
    "같음": (("uc-5",), lambda: FakePlacer({"verdict": "same", "target": TARGET})),
    "부딪침": (("uc-5",), lambda: clash_placer(TARGET, "깊이는 350mm", "받침은 두 줄")),
}


@pytest.mark.parametrize("chats, placer", SAVED.values(), ids=SAVED)
def test_the_saved_rows_are_the_same(channel, monkeypatch, chats, placer):  # noqa: F811
    def one(module, patch):
        start_over()
        on(**{old_run.AUTO_FIELD: True})
        turns = [handed(chat, reply=SAID, anchor=f"m-{chat}") for chat in chats]
        gates, place = (old_gates, old_place) if module is old_resort else (new_gates, new_place)
        common = dict(reason="합성 — 쌓인 카드", proposer=module.Proposer.agent_named(module.AGENT), now=naive(NOW), known=SAID,
                      evidence=[*(f"case:{turn}" for turn in turns), "staff:mgr-1"])
        text = f"{module.current_object(db_session, TARGET).text} {ADDED}"
        assert gates._differs_card(db_session, TARGET, title="합성 선반 깊이", text=text, number=1, common=common, now=NOW,
                                   seen=[], clash="") == "conflict_card"
        db_session.commit()
        with judge_source(no_conflict), place.placer_source(placer()):
            return list(module.resort_cards(db_session, now=NOW).items()), saved_rows()
    counts, rows = both(monkeypatch, (old_resort, new_resort), one)
    assert dict(counts)["checked"] == 1 and dict(counts)["halted"] is None and rows["brain_changes"]
