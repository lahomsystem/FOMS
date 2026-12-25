"""길던 함수를 나눈 곳이 옛것과 같은 갈래로 가는지 본다. 부르는 것을 모두 적는 가짜로 바꿔 놓고 옛것과 새것의 적힌 차례를 견준다."""

from __future__ import annotations

import contextlib
import importlib
import itertools
import types
from collections import Counter
from typing import Any

import pytest

from foms.areas.knowledge.service.items.scope import Viewer
from tests.domains.test_knowledge_smaller_parts import outcome, pair
from tests.support.brain_support import NOW

Calls = list[Any]


def watch(monkeypatch: pytest.MonkeyPatch, module: Any, answers: dict[str, Any], calls: Calls) -> None:
    """모듈의 함수들을 부른 것을 적고 ``answers`` 의 답을 주는 가짜로 바꾼다(답이 함수면 불러서 답을 얻는다)."""
    def note(name: str, answer: Any) -> Any:
        def fake(*args: Any, **kw: Any) -> Any:
            calls.append((name, args[1:], dict(sorted(kw.items()))))
            return answer(*args, **kw) if callable(answer) else answer
        return fake
    for name, answer in answers.items():
        monkeypatch.setattr(module, name, note(name, answer))


def _run() -> Any:
    return types.SimpleNamespace(skipped=Counter(), links=[], retires=[], session=None, brand="LAHOM", today="오늘")


# 계획 → 제안

def _old_items(module: Any) -> list[dict[str, Any]]:
    facts = (None, {"type": module.RULE_TYPE, "applies_to": ["가"]}, {"type": module.RULE_TYPE, "applies_to": []},
             {"type": "policy"}, {"type": "process_step"}, {"type": "brand"}, {"type": "모름"}, {"held": 1, "type": "policy"}, "글")
    basis = sorted(module.PRICE_BASES)[0]
    prices = (None, {"basis": basis, "value_from_hint": ["계산"]}, {"split_into": [{"id": 1}], "basis": basis},
              {"basis": "모름", "condition_hint": ["ㄱ", "ㄴ"]}, {"held": 1})
    return [{"id": f"{kind}/{n}", "fact_to": fact, "price_rule": price, "brand_split": n % 2}
            for kind in ("fact", module.PRICE_RULE_TYPE, "없음") for n, (fact, price) in enumerate(itertools.product(facts, prices))]


def test_moved_items_go_the_same_way(monkeypatch: pytest.MonkeyPatch) -> None:
    heard = []
    for module in pair("plan", "plan_proposals"):
        calls: Calls = []
        watch(monkeypatch, module, {
            "held": lambda _run, block: bool(block.get("held")),
            "_row": lambda _run, one: None if one.startswith("없음") else types.SimpleNamespace(
                item_key=f"키/{one}", item_type=one.split("/")[0], brand="COMMON"),
            "rule_ends": lambda _run, names: list(names or []), "rule_links": lambda _run, *rest: [rest],
            **dict.fromkeys(("copy_links", "step_link", "decided_links", "_retype", "_update", "_child", "value_links"))}, calls)
        run = _run()
        module._items(run, [{"id": "막힘", "held": 1}, *_old_items(module)])
        heard.append((calls, run.skipped, run.links))
    assert heard[0] == heard[1]
    assert {call[0] for call in heard[0][0]} >= {"_retype", "_update", "_child", "value_links", "rule_links"}
    assert set(heard[0][1]) >= {"item_missing", "orphan_rule", "retyped", "retype_brand", "retype_unknown", "condition_hint"}


def _new_rows(module: Any) -> list[Any]:
    kinds = (*module.NEW_TYPES, *module.TYPE_KINDS, "모름")
    extras = ({}, {"text": "한 줄 글이에요.", "brand": "LAHOM", "props": {"unit": "mm", "a": ""}}, {"erp": "없는단계", "applies_to": ["가"]},
              {"erp": "erp:stage/measure", "value_from_hint": ["계산"], "born_links": [["broader", "나/다"], ["짧음"]]}, {"held": 1})
    group = module.SITUATION_GROUP_HEAD
    keys = ("option/synth-one", "situation/synth-child", f"{group}synth", "틀린 키")
    return ["글", *({"type": kind, "key": key, "pref_label": "합성 이름", **extra}
                   for kind, key, extra in itertools.product(kinds, keys, extras))]


@pytest.mark.parametrize("linked, grouped", [(frozenset(), None), (frozenset({"situation/synth-child"}), None),
                                             (frozenset(), {"situation/synth-child": frozenset({"situation/g"})})])
def test_new_items_go_the_same_way(linked: frozenset[str], grouped: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    heard = []
    for module in pair("plan", "plan_proposals"):
        calls: Calls = []
        watch(monkeypatch, module, {
            "held": lambda _run, block: bool(block.get("held")), "_row": None, "rule_ends": lambda _run, names: list(names or []),
            "_group_exists": lambda _run, key, made: key == "situation/g" or key in made,
            "_doc_create": None, "value_links": None, "create_item": None}, calls)
        run = _run()
        module._new_items(run, _new_rows(module), linked, grouped)
        heard.append((repr(calls), run.skipped))
        assert {call[0] for call in calls} >= {"_doc_create", "create_item"}
    assert heard[0] == heard[1]
    assert set(heard[0][1]) >= {"orphan_rule", "unknown_type", "shape", "situation_text"}


# 되돌리기

def test_a_line_is_undone_the_same_way(monkeypatch: pytest.MonkeyPatch) -> None:
    old, new = pair("change", "change_request_apply")
    seen = Counter()
    cases = itertools.product(("update", "retire", "create", "link_add", "link_remove"), (None, 3, 4), (False, True),
                              (None, "바뀐 칸이 없다", "다른 까닭"), (False, True))
    for op, version, flag, stop, found in cases:
        change = types.SimpleNamespace(op=op, item_key="가/나", result_version=3, base_version=2, link_kind="applies_to",
                                       link_from="가/나", link_to="다/라", id=9)
        heard = []
        for module in (old, new):
            calls: Calls = []

            def rollback(*_args: Any, _module: Any = module, **_kw: Any) -> str:
                if stop:
                    raise _module.BrainTargetError(stop)
                return "되돌림"
            now = None if version is None else types.SimpleNamespace(version=version)
            watch(monkeypatch, module, {
                "current_object": now, "current_link": now, "touching": {"human_links_closed": [1] if flag else []},
                "propose_rollback": rollback, "propose_delete": "지움", "propose_link": "연결", "_later_link_change": flag,
                "values_of": {"가": 1, "나": None}}, calls)
            row = types.SimpleNamespace(version=2) if found else None
            session = types.SimpleNamespace(execute=lambda _q, row=row: types.SimpleNamespace(scalar_one_or_none=lambda: row))
            ctx = {"reason": "까닭", "proposer": "사람", "now": NOW}
            answer = outcome(lambda: module._undo_change(session, change, ctx))
            heard.append((answer, [call for call in calls if call[0] not in ("current_object", "current_link")]))
        assert heard[0] == heard[1]
        seen[str(heard[0][0])] += 1
    assert len(seen) >= 7


@pytest.mark.parametrize("name, call", [("merge_apply", "undo_merge"), ("bundle_apply", "undo_bundle")])
def test_a_card_is_refused_the_same_way(name: str, call: str,
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    old, new = pair("links", name)
    undo_card = importlib.import_module(f"{new.__package__}.undo_card")
    mine = old.MERGE_ACTION if name == "merge_apply" else sorted(old.BUNDLE_ACTIONS)[0]
    people = [Viewer(user_id=1, role="ADMIN", team=None, internal=True), Viewer(user_id=1, role="STAFF", team="CS", internal=True),
              Viewer(user_id=None, role="ADMIN", team=None, internal=True),
              Viewer(user_id=1, role="ADMIN", team=None, internal=False)]
    cards = [None, *(types.SimpleNamespace(id=5, status=status, action=act, decided_action=decided) for status, act, decided
                     in itertools.product(("applied", "open"), (mine, "다른 것", None), (None, old.UNDONE)))]
    seen = set()
    for person, card, number in itertools.product(people, cards, ("5", "글", None)):
        heard = []
        for module in (old, new):
            monkeypatch.setattr(undo_card if module is new else module, "viewer_of", lambda _actor, person=person: person)
            monkeypatch.setattr(module, "children", lambda _s, one: (_ for _ in ()).throw(LookupError(f"여기까지 {one.id}")))
            session = types.SimpleNamespace(execute=lambda _q, card=card: types.SimpleNamespace(scalar_one_or_none=lambda: card))
            heard.append(outcome(lambda: getattr(module, call)(session, number, actor=object(), now=NOW, host=None)))
        assert heard[0] == heard[1]
        seen.add(heard[0][1])
    assert len(seen) == 4


# 묶음 결정

def test_a_group_is_decided_the_same_way(monkeypatch: pytest.MonkeyPatch) -> None:
    heard = []
    for module in pair("inbox", "group_decide"):
        calls: Calls = []

        def apply(_session: Any, change_id: int, _module: Any = module, **_how: Any) -> Any:
            if change_id == 3:
                raise _module.BrainError("막힘")
            return types.SimpleNamespace(version=change_id + 1, release_no=change_id + 2)
        watch(monkeypatch, module, {"_locked": None, "_find_group": {"id": "묶음"}, "confirm_value": ("칸", "값"),
                                    "reject_decision": None, "apply_decision": apply}, calls)
        row = types.SimpleNamespace(op="create", fields={}, item_type="term", base_version=4)
        session = types.SimpleNamespace(execute=lambda _q, row=row: types.SimpleNamespace(one=lambda: row),
                                        begin_nested=contextlib.nullcontext)
        answers = [outcome(lambda ids=ids, wrong=wrong, ms=ms: module.decide_group(session, "사람", ids, wrong, ms, now=NOW))
                   for ids, wrong, ms in (([1, 2, 3, 4], [2], 8000), ([1, 3], None, None), ([1], [1], 100), ([1], [2], 1), ([], None, 1))]
        heard.append((answers, calls))
    assert heard[0] == heard[1]
    assert heard[0][0][0]["rejected"] and heard[0][0][0]["failed"] and heard[0][0][0]["applied"]


# 카드의 전 → 후 · 묶인 줄

def test_the_before_and_after_rows_are_the_same() -> None:
    old, new = pair("inbox", "inbox")
    change = {"before": "가", "after": "나"}
    kinds = ({}, None, {"text": change, "name": change, "없는 칸": change, "valid_from": change},
             {"payload": {"before": {"aliases": ["가"]}, "after": {"aliases": ["나"], "pref_label": "다"}}, "kind": change})
    for op, fields, item_type in itertools.product(("create", "update", "retire", "link_add"), kinds, ("term", "option", "price_rule")):
        one = types.SimpleNamespace(op=op, fields=fields, item_type=item_type)
        assert old._diff(one) == new._diff(one)


def test_lines_of_a_new_item_are_tied_the_same() -> None:
    old, new = pair("change", "change_request_check")

    def lines(create_blocked: bool, link_blocked: bool, item_type: str, with_link: bool) -> list[dict[str, Any]]:
        made = [{"no": 1, "kind": "create", "plan": {"new": "new:1", "type": item_type}, "check": "막힘" if create_blocked else None},
                {"no": 2, "kind": "create", "plan": {"new": "new:2", "type": old.RULE_TYPE}, "check": None}]
        links = [{"no": 3, "kind": "link_add", "plan": {"new": "new:1", "kind": "applies_to"}, "check": "막힘" if link_blocked else None},
                 {"no": 4, "kind": "link_add", "plan": {"new": "new:2", "kind": "about"}, "check": None},
                 {"no": 5, "kind": "link_add", "plan": {"new": None, "kind": "about"}, "check": None}]
        return [{**line, "state": "preview"} for line in made + (links if with_link else [])]
    for case in itertools.product((False, True), (False, True), (old.RULE_TYPE, "fact"), (False, True)):
        was, now = lines(*case), lines(*case)
        old._tie_new_links(was)
        new._tie_new_links(now)
        assert was == now


# 알림 한 줄

def test_the_same_notices_are_made(monkeypatch: pytest.MonkeyPatch) -> None:
    notices = importlib.import_module("foms.areas.knowledge.service.items.notices")
    sender = types.SimpleNamespace(id="7", name="합성 직원")
    asked = types.SimpleNamespace(id=5, asker_id=7, masked_question="긴 질문  " * 60)
    heard = []
    for team_ask, applied in zip(pair("ask", "chat_team_ask"), pair("change", "change_request_apply"), strict=True):
        made: Calls = []

        def add(note: Any, made: Calls = made) -> None:
            note.id = len(made) + 1
            made.append({c.name: getattr(note, c.name) for c in note.__table__.columns if c.name != "created_at"})
        session = types.SimpleNamespace(add=add, flush=lambda made=made: made.append("flush"),
                                        get=lambda *_a: asked)

        def fan_out(_session: Any, note: Any, actor_user_id: int, made: Calls = made) -> None:
            made.append(("fan_out", note.id, actor_user_id))
        for module in (team_ask, applied) if hasattr(team_ask, "fan_out_new_notification") else (notices,):
            monkeypatch.setattr(module, "fan_out_new_notification", fan_out)
        monkeypatch.setattr(team_ask, "team_of", lambda _row: "CS")
        monkeypatch.setattr(team_ask, "already_sent", lambda *_a: False)
        monkeypatch.setattr(team_ask, "_recipients", lambda *_a: [11, 12])
        applied._notify(session, types.SimpleNamespace(id=3, created_by=9), sender,
                        [{"state": applied.STATE_APPLIED}, {"state": applied.STATE_PENDING}, {"state": "다른 것"}])
        heard.append((made, team_ask, session))
    assert heard[0][0] == heard[1][0] and len(heard[0][0]) == 3
    answers = [module.ask_team(session, user=sender, question_id=5) for _made, module, session in heard]
    assert answers[0] == answers[1] and answers[0]["sent"] == 2
    assert heard[0][0] == heard[1][0]
