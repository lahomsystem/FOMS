"""지식 항목의 틀 검사 · 낱말 기억 · 결정 시간 어림과, 제안에 앞선 검사(칸 꼴 · 이름 말하기 · 판정자 · 사진 카드)가 옛 함수와 같은 답을 내는지 견준다.

반영과 딸린 연결은 ``test_knowledge_propose_split`` 이 본다.
"""
from __future__ import annotations

import datetime
import dataclasses
import importlib
import itertools
import types
from typing import Any

import pytest
from sqlalchemy import select

from db import db_session
from foms.areas.knowledge.service.items import metrics as new_metrics
from foms.areas.knowledge.service.items import schemas as new_schemas
from foms.areas.knowledge.service.items import word_search as new_words
from foms.persistence.brain.models import BrainChange
from models import SecurityLog
from tests.domains.test_brain_photo_cards import PEOPLE, card, cards
from tests.domains.test_knowledge_propose_split import DOC, NEW, Side, tell
from tests.support.brain_support import NOW, no_conflict, person

# 새 코드로 돌릴 때도 옛 모듈 그대로여야 견줄 수 있어 이름으로 부른다(tests/support/knowledge_paths.py)
old_metrics = importlib.import_module("foms.services.brain.metrics")
old_schemas = importlib.import_module("foms.services.brain.schemas")
old_words = importlib.import_module("foms.services.brain.word_search")

#: 자료형마다 맞는 값과 틀린 값 — 모든 칸에 모든 값을 넣어 본다.
VALUES: tuple[Any, ...] = (
    None, "", "글", "ㄱ" * 5000, 0, -1, 3, 7.5, 7.0, 100_000, 100_001, 1e12, True, False, float("inf"), [], {}, {"글": 1},
    "2026-11-02", "2026-11-32", "2026-11-02T10:00", "2026-11-02T10", "2026-11-02 99:99", "D12", "12", "D123456",
    ["글"], [" "], ["ㄱ" * 200], ["ㄱ" * 201], [1], ["hinged"], ["hinged", "모름"], ["mon"] * 8, ["hinged"] * 5, ["글"] * 40, ("hinged",),
    "hinge", "mm", "inner", "calc", "general", "promotion", "RECEIVED", "part",
)
TYPES = (*old_schemas.TYPE_SCHEMAS, *old_schemas.UNSCHEMA_TYPES, "없는 유형", None)


def outcome(call: Any) -> tuple[str, Any]:
    """답 또는 오류의 이름 · 글."""
    try:
        return "ok", call()
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 옛것과 같은지 견준다
        return type(exc).__name__, str(exc)


def both_problems(values: Any, item_type: str | None) -> list[str]:
    """틀 검사의 답(옛것과 새것이 같은지 본 뒤 돌려준다)."""
    old = outcome(lambda: old_schemas.schema_problems(values, item_type))
    assert outcome(lambda: new_schemas.schema_problems(values, item_type)) == old, (item_type, values)
    return old[1]


@pytest.mark.parametrize("item_type", list(old_schemas.TYPE_SCHEMAS))
def test_every_field_gives_the_same_reason_for_every_value(item_type: str) -> None:
    reasons = set()
    for old, new in zip(old_schemas.TYPE_SCHEMAS[item_type], new_schemas.TYPE_SCHEMAS[item_type], strict=True):
        for value in VALUES:
            if old_schemas._empty(value):
                continue
            answer = outcome(lambda old=old, value=value: old_schemas._value_problem(old, value))
            assert outcome(lambda new=new, value=value: new_schemas._value_problem(new, value)) == answer, (old.path, value)
            reasons.add(answer[1])
    assert None in reasons and len(reasons) > 1


def test_field_limits_that_no_type_uses_yet() -> None:
    """지금 유형 틀에 없는 짝(상한 없음 · 한쪽 끝만)도 옛 함수와 같다."""
    limits: list[dict[str, Any]] = [
        {}, {"low": 1}, {"high": 5}, {"low": 1, "high": 5, "unit": "개"}, {"low": 0.5, "high": 1234567},
        {"max_len": 2}, {"pattern": r"D\d"}, {"max_items": 1}, {"choices": ("글", "hinged")},
        {"choices": ("hinged",), "max_items": 1}, {"max_len": 1, "max_items": 2}]
    kinds = ("int", "number", "text", "list", "date", "datetime", "enum", "모르는 자료형")
    for limit, kind, value in itertools.product(limits, kinds, VALUES):
        old, new = (m.Prop("payload.x", "칸", kind, **limit) for m in (old_schemas, new_schemas))
        assert outcome(lambda new=new, value=value: new_schemas._value_problem(new, value)) == outcome(
            lambda old=old, value=value: old_schemas._value_problem(old, value)), (limit, kind, value)


@pytest.mark.parametrize("item_type", TYPES)
def test_schema_problems_of_every_type(item_type: str | None) -> None:
    for status, kind, text in itertools.product(("active", "retired", None), ("import", "decision", None), ("글", None)):
        base = {"text": text, "status": status, "evidence_kind": kind}
        for payload in (None, {}, "글", {"없는 칸": 1}, {"aliases": ["글"]}, {"aliases": "글"}):
            both_problems({**base, "payload": payload}, item_type)
        for prop in old_schemas.TYPE_SCHEMAS.get(item_type or "", ()):
            for value in VALUES:
                name = prop.path.removeprefix("payload.")
                both_problems({**base, "payload": {name: value}} if name != prop.path else {**base, name: value}, item_type)


@pytest.mark.parametrize(("item_type", "values", "word"), [
    ("spec", {"payload": {"value": 3}}, "단위"),
    ("spec", {"payload": {"value": 3, "unit": "mm"}}, None),
    ("spec", {"payload": {"value": 0}}, "단위"),
    ("spec", {"payload": {"unit": "mm"}}, None),
    ("option", {"payload": {"unit": None, "value": 3}}, None),
    ("spec", {"payload": {"low": 5, "high": 3}}, "low"),
    ("spec", {"payload": {"low": 3, "high": 3}}, None),
    ("spec", {"payload": {"low": "글", "high": 3}}, "low"),
    ("spec", {"payload": {"low": 5, "high": 3, "value": 3}}, "low"),
    ("price_rule", {"payload": {"band_low": 9, "band_high": 1}, "checked_at": "2026-11-01"}, "band_low"),
    ("product_line", {"payload": {"min_width_mm": 900, "max_width_mm": 100}}, "min_width_mm"),
    ("policy", {"payload": {"policy_kind": "promotion"}, "checked_at": "2026-11-01"}, "valid_to"),
    ("policy", {"payload": {"policy_kind": "promotion"}, "checked_at": "2026-11-01", "valid_to": "2026-12-01"}, None),
    ("policy", {"payload": {"policy_kind": "general"}, "checked_at": "2026-11-01"}, None),
])
def test_rules_between_fields(item_type: str, values: dict[str, Any], word: str | None) -> None:
    problems = both_problems({"text": "글", "status": "active", **values}, item_type)
    text = " / ".join(problems)
    assert word in text if word else "단위" not in text and "valid_to" not in text and "low" not in text


def test_a_value_outside_its_ends_is_told_the_same() -> None:
    ends = (None, 3, 5, 5.0, 7, "글", True)
    told = {(low, high, value): " / ".join(both_problems(
        {"text": "글", "status": "active", "payload": {"low": low, "high": high, "value": value, "unit": "mm"}}, "spec"))
        for low, high, value in itertools.product(ends, repeat=3)}
    outside = {case for case, text in told.items() if "끝 밖이다" in text}
    assert {(5, None, 3), (None, 5, 7), (3, 5, 7)} <= outside and not {(3, 5, 5), (5, 7, 5), (None, 7, 3)} & outside


def test_closed_columns_and_half_schemas_are_told_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    for payload in ({"나" * 45: 1, "가": 1, 3: 1}, {"at": 1, "": 1}, {"policy_kind": "promotion"}):
        for item_type in TYPES:
            both_problems({"text": "글", "status": "active", "checked_at": "2026-11-01", "payload": payload}, item_type)
    for module in (old_schemas, new_schemas):
        monkeypatch.setitem(module.TYPE_SCHEMAS, "합성 유형", (module.Prop("payload.value", "값", "number"),))
    assert both_problems({"payload": {"value": 3}}, "합성 유형") == []


class Splitter:
    """띄어쓰기로 나누고 몇 번 불렸는지 세는 가짜 나누개."""

    def __init__(self) -> None:
        self.asked: list[str | None] = []

    def __call__(self, text: str | None) -> list[str]:
        self.asked.append(text)
        return (text or "").split()


@pytest.fixture
def splitters(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, Splitter]]:
    pairs = [(old_words, Splitter()), (new_words, Splitter())]
    for module, splitter in pairs:
        module._reset_for_tests()
        monkeypatch.setattr(module, "tokens", splitter)
    yield pairs
    for module, _splitter in pairs:
        module._reset_for_tests()


def _item_words(module: Any) -> list[Any]:
    """기억이 갈리는 자리마다 한 번씩 — 처음 · 같은 판 · 새 판 · 판 없음 · 빈 글 · 다른 키."""
    ask = module.item_tokens
    return [ask("a", 1, "가 나"), ask("a", 1, "바뀐 글"), ask("a", 2, "다"), ask("a", "2", "라"), ask("a", None, "마"),
            ask("a", None, "바"), ask("b", 1, None), ask("b", 1, "사"), ask("a", 1, "아")]


def test_words_of_an_item_are_remembered_by_version(splitters: list[tuple[Any, Splitter]]) -> None:
    answers = [(_item_words(module), splitter.asked) for module, splitter in splitters]
    assert answers[0] == answers[1]
    assert answers[0][1] == ["가 나", "다", "마", "바", None]


def _overflow(module: Any) -> list[Any]:
    """상한만큼 채우고, 첫 것을 다시 쓴 뒤 하나 더 넣는다 — 밀려나는 것은 둘째여야 한다."""
    for number in range(module.CACHE_SIZE):
        module.item_tokens(f"k{number}", 1, "처음")
    module.item_tokens("k0", 1, "다시")
    module.item_tokens("넘침", 1, "처음")
    return [module.item_tokens(key, 1, "다시") for key in ("k0", "k2", "k1", "k3", "넘침")]


def test_the_word_least_recently_used_is_forgotten_first(splitters: list[tuple[Any, Splitter]]) -> None:
    old, new = (_overflow(module) for module, _splitter in splitters)
    assert new == old
    assert [words == ("다시",) for words in old] == [False, False, True, True, False]


def test_reset_forgets_words_and_the_failure(splitters: list[tuple[Any, Splitter]]) -> None:
    for module, splitter in splitters:
        module._STATE["failed"] = "missing_package"
        module.item_tokens("a", 1, "가")
        module._reset_for_tests()
        assert module._STATE["failed"] is None
        assert module.item_tokens("a", 1, "나") == ("나",) and splitter.asked == ["가", "나"]


def _decided(user: int | None, count: int, detail: Any, *, action: str = "BRAIN_APPLY",
             at: datetime.datetime = NOW) -> None:
    """결정 감사 줄 ``count`` 개."""
    db_session.add_all(SecurityLog(user_id=user, action=action, target_type="brain_change", timestamp=at, message="합성",
                                   detail=detail) for _ in range(count))


def _estimates(module: Any) -> list[Any]:
    """어림을 차례로 묻는다 — 기억 · 받은 답을 고침 · 다음 10분 · 비우기."""
    module.clear_estimates()
    first = module.bin_estimates(db_session, NOW)
    first["고침"] = 1
    _decided(7, 40, {"bin": "rules", "ms": 90_000})
    db_session.commit()
    answers = [module.bin_estimates(db_session, NOW + datetime.timedelta(minutes=m)) for m in (9, 10, 0)]
    db_session.query(SecurityLog).filter(SecurityLog.user_id == 7).delete()
    db_session.commit()
    module.clear_estimates()
    answers.append(module.bin_estimates(db_session, NOW))
    module.clear_estimates()
    return [first, *answers]


def test_estimates_are_counted_and_remembered_the_same(app: Any) -> None:
    measure = person(db_session, old_metrics.MEASURE_USER).id
    _decided(5, 11, {"bin": "rules", "ms": 12_000})
    _decided(5, 10, {"bin": "content", "ms": 5000})  # 열 줄 — 아직 못 쓴다
    _decided(5, 6, {"bin": "fast", "ms": 100})
    _decided(None, 6, {"bin": "fast", "ms": 300}, action="BRAIN_REJECT")
    _decided(measure, 30, {"bin": "measured", "ms": 100})
    _decided(5, 30, {"bin": "old", "ms": 100}, at=NOW - datetime.timedelta(days=31))
    _decided(5, 11, {"bin": "edge", "ms": 13_500}, at=NOW - datetime.timedelta(days=30))
    _decided(5, 30, {"bin": "other", "ms": 100}, action="BRAIN_OTHER")
    for broken in ({"bin": 3, "ms": 100}, {"bin": "zero", "ms": 0}, {"bin": "none"}, {"ms": 100}, None, ["글"]):
        _decided(5, 11, broken)
    db_session.commit()
    old, new = _estimates(old_metrics), _estimates(new_metrics)
    assert new == old
    assert old[0] == {"rules": 12, "fast": 1, "edge": 14, "고침": 1} and old[1] == {"rules": 12, "fast": 1, "edge": 14}
    assert [answer["rules"] for answer in old[2:]] == [90, 90, 12]


def test_estimates_look_at_the_newest_rows_only(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _decided(5, 11, {"bin": "early", "ms": 5000})
    db_session.commit()
    _decided(5, 11, {"bin": "late", "ms": 9000})
    db_session.commit()
    for module in (old_metrics, new_metrics):
        monkeypatch.setattr(module, "EST_SCAN", 11)
        module.clear_estimates()
        assert module.bin_estimates(db_session, NOW) == {"late": 9}
        module.clear_estimates()


# ── 사진 카드 ─────────────────────────────────────────────────────────────
def _photo_world(side: Side) -> None:
    """사진 카드가 부딪칠 것들 — 같은 키 · 같은 문서 이름 · 기다리는 제안 · 거절한 카드."""
    for slug, item_type, key in (("synth-rule", "policy", "lahom/synth-rule"),
                                 ("photo-exists", "fact", "lahom/photo-exists"),
                                 ("photo-by-doc", "fact", "lahom/other-key")):
        side.make(key, item_type, brand="LAHOM", payload={"doc_id": slug, **DOC})
    side.born("lahom/photo-waiting", "fact")
    side.born("conflict/lahom-photo-asked", "conflict")
    about = {"about": "lahom/synth-rule", "overlap": "conflicts:synth-rule"}
    side.photo_cards.file_card(db_session, card("refused"), known="", now=NOW, seen=set())
    side.photo_cards.file_card(db_session, card("refused-about", **about), known="", now=NOW, seen=set())
    for change in db_session.execute(select(BrainChange).where(BrainChange.item_key.contains("refused"))).scalars():
        change.status, change.reject_code = "rejected", "other"


def _photo_cards() -> list[Any]:
    """갈래마다 하나씩인 사진 카드들."""
    about = {"about": "lahom/synth-rule", "overlap": "conflicts:synth-rule"}
    return [None, "글", *cards(), card("door-sag"), card("by-doc"), card("by-doc", **about),
            card("known-money", text="합성 비용 88888원"), card("two", title=chr(0x5BB6) + "77777"), card("waiting"), card("asked", **about),
            card("refused"), card("refused-about", **about), card("picked-money", text="합성 비용 77777원"),
            card("picked-exists", overlap="same_as:lahom/synth-rule"), card("picked-lonely", people=PEOPLE[:1]),
            card("picked-hanja", text=chr(0x5BB6)), card("picked-both", text=chr(0x5BB6), title=chr(0x5BB6)),
            card("picked-about", text=chr(0x5BB6), **about), card("picked-shape", kind="fact", brand="haud"),
            card("numbers", title="합성 77777"), card("numbers-about", title="합성 77777", **about),
            card("note-hanja", note=chr(0x5BB6), title=chr(0x5BB6))]


PICKED = [f"lahom/photo-picked-{name}" for name in ("money", "exists", "lonely", "hanja", "both", "about")]


def test_photo_cards_end_the_same(app):
    def story(side: Side) -> Any:
        _photo_world(side)
        seen: set[str] = set()
        return lambda: [(outcome(lambda raw=raw: side.photo_cards.file_card(
            db_session, raw, known="합성 88888", now=NOW, seen=seen, owner_picked=PICKED)), sorted(seen))
            for raw in _photo_cards()]
    (_kind, answers), _left = tell(story)
    ended = {(answer[0], *answer[1]) for (_ok, answer), _seen in answers}
    assert {("blocked", "shape"), ("skipped", "same_as"), ("skipped", "duplicate"), ("blocked", "evidence"),
            ("skipped", "existing"), ("skipped", "open_proposal"), ("skipped", "rejected_before"),
            ("blocked", "about_missing"), ("blocked", "hanja"), ("blocked", "numbers"), ("filed",)} <= ended


@pytest.mark.parametrize("error, ended", [
    (("BrainGateError", list("hgfedcbah")), ("blocked", tuple("abcdefgh"))),
    (("BrainRejectedError", "other"), ("skipped", ("rejected_before",))),
    (("BrainShapeError", ["글"]), ("blocked", ("shape",))), (("BrainTargetError", "글"), ("skipped", ("existing",))),
    (("BrainConflictError", 1), None)])
def test_photo_card_errors_become_the_same_codes(app, monkeypatch, error, ended):
    """제안 길이 던진 오류마다 같은 까닭 코드 — 모르는 오류는 그대로 올라간다."""
    def story(side: Side) -> Any:
        def stop(*_args: Any, **_kwargs: Any) -> Any:
            raise getattr(side.errors, error[0])(error[1])
        monkeypatch.setattr(side.photo_cards, "propose_create", stop)
        return lambda: side.photo_cards.file_card(db_session, card("a"), known="", now=NOW, seen=set())
    answered, _left = tell(story)
    assert answered[1] == ended if ended else answered[0] == error[0]


def test_photo_card_failures_are_in_name_order(app, monkeypatch):
    def story(side: Side) -> Any:
        monkeypatch.setattr(side.photo_cards, "side_gates", lambda *_args: list("hgfedcbah"))
        return lambda: side.photo_cards.file_card(db_session, card("a"), known="", now=NOW, seen=set())
    assert tell(story)[0] == ("ok", ("blocked", tuple("abcdefgh")))


# ── 꼴 검사 · 이름 말하기 · 판정자 ────────────────────────────────────────
def _pair(name: str) -> tuple[Any, Any]:
    return importlib.import_module(f"foms.services.brain.{name}"), importlib.import_module(f"{NEW}.propose.{name}")


def test_born_lines_read_the_same():
    old, new = _pair("born_links")
    heads = ("link:", "link_to:", "case:", "", "Link:")
    rests = ("uses:common/a", "uses:common/a@ai", "uses:", ":common/a", "uses", "@ai", "uses:@ai", "uses:a:b", "")
    lines: list[Any] = [head + rest for head, rest in itertools.product(heads, rests)] + [None, 3, ["link:uses:a"]]
    answers = [[dataclasses.astuple(line) for line in module.parse(given)]
               for given in (None, [], lines, lines[::-1], *([line] for line in lines)) for module in (old, new)]
    assert answers[::2] == answers[1::2]
    assert ("in", "uses", "common/a", False) in answers[4] and ("in", "uses", "common/a", True) in answers[6]


SIZES = {"evidence_ref": (None, "", "근거", "ㄱ" * 200, "ㄱ" * 5000, "두\n줄", 3),
         "payload": (None, {}, {"글": "ㄱ"}, {"글": "ㄱ" * 200_000}, {"글": "ㄱ" * 19_991},
                     {"글": "ㄱ" * 19_992}, [], "글", 3)}
BODY = {**SIZES, "name": (None, "", "이름", "ㄱ" * 5000, "두\n줄", 3), "text": (None, "", "글", "ㄱ" * 2000, "ㄱ" * 2001, 3),
        "copies": (None, [], ["사본"], ["사본"] * 50, ["사본"] * 51, [""], "사본", [3])}
LINK = {**SIZES, "confidence": ("confirmed", None, "모름"), "evidence_kind": (None, "case", "모름"),
        "valid_from": (None, "2026-11-02", "모름"), "모르는 칸": (None,), "가" * 45: (None,), 3: (None,)}


def _filled(columns: dict[str, tuple[Any, ...]], **base: Any) -> list[dict[str, Any]]:
    """칸 둘씩 모든 값을 넣은 자료(문제가 겹칠 때의 차례까지 본다)."""
    return [{**base, a: x, b: y} for a, b in itertools.combinations(columns, 2) for x in columns[a] for y in columns[b]]


def test_value_columns_are_checked_the_same():
    old, new = _pair("gates")
    bodies = _filled(BODY, name="이름")
    links = _filled(LINK, confidence="confirmed")
    kinds = (None, "uses", "copy_in", "value_from", "모름")
    assert [old._body_problems(v) for v in bodies] == [new._body_problems(v) for v in bodies]
    assert ([old.link_problems(v, k) for v in links for k in kinds] == [new.link_problems(v, k) for v in links for k in kinds])
    assert max(len(new.link_problems(v)) for v in links) >= 2 and new._body_problems({"name": "이름"}) == []


def test_named_pairs_are_counted_the_same():
    old, new = _pair("quality")
    names = ("문짝", "문", "문문", "여닫이 문짝", "Door", "서랍", "")
    kinds = ("product_line", "term", "spec", "build_rule", "owner_decision", "question")
    rows = [types.SimpleNamespace(item_key=f"common/{n}", item_type=kinds[n % 6], name=names[n % 7],
                                  text=("문문문 " + names[(n * 3) % 7] + " 와 DOOR " + names[(n * 5) % 7]) if n % 4 else None,
                                  payload={"aliases": [names[(n * 2) % 7], "여닫이"]} if n % 3 else None)
            for n in range(24)]
    tied = {frozenset((f"common/{n}", f"common/{n + 1}")) for n in range(0, 24, 2)}
    for size, ties in itertools.product((0, 1, 2, 5, 12, 24), (set(), tied)):
        assert old.mention_pairs(rows[:size], ties) == new.mention_pairs(rows[:size], ties)
    opening = [types.SimpleNamespace(item_key=f"common/{n}", item_type="term", name=name, text=text, payload=None)
               for n, (name, text) in enumerate((("여닫이 문짝", "미닫이 문짝 글"), ("미닫이 문짝", "글"), ("서랍 손잡이", "여닫이 문짝 글")))]
    assert old.mention_pairs(opening, set()) == new.mention_pairs(opening, set()) == {"open": 2, "blocked": 0}
    first_and_last = {frozenset(("common/0", "common/2"))}
    assert old.mention_pairs(opening, first_and_last) == new.mention_pairs(opening, first_and_last) == {"open": 1, "blocked": 0}
    full = new.mention_pairs(rows, tied)
    assert full["open"] and full["blocked"] and full != new.mention_pairs(rows, set())


def test_the_same_judge_is_on_top(app):
    """판정자를 끼우고 빼는 차례마다 지금 판정자와 끼운 판정자."""
    def second(*_args: Any) -> bool:
        return True
    for module in _pair("ai_gates"):
        tops = [(module._judge() is module.default_judge, module.pushed_judge())]
        with module.judge_source(no_conflict):
            tops.append((module._judge(), module.pushed_judge()))
            with module.judge_source(second):
                tops.append((module._judge(), module.pushed_judge()))
            with module.judge_source(module.default_judge):
                tops.append((module._judge() is module.default_judge, module.pushed_judge() is module.default_judge))
            tops.append((module._judge(), module.pushed_judge()))
        tops.append((module._judge() is module.default_judge, module.pushed_judge()))
        assert tops == [(True, None), (no_conflict, no_conflict), (second, second), (True, True),
                        (no_conflict, no_conflict), (True, None)]


@pytest.mark.parametrize("answer", [True, False, None])
def test_conflict_gate_asks_the_judge_the_same(app, answer):
    def story(side: Side) -> Any:
        side.make("common/a", "term", name="합성 문짝", text="합성 문짝 글")

        def judge(*_args: Any) -> bool:
            if answer is None:
                raise side.ai_gates.JudgeUnavailable("judge_off")
            return answer

        def ask() -> Any:
            with side.ai_gates.judge_source(judge):
                return side.ai_gates.conflict_gate(db_session, op="update", key="common/a", item_type="term",
                                                   texts=["합성 문짝 새 글"], today=NOW.date())
        return ask
    assert tell(story)[0] == ("ok", {True: "fail", False: "pass", None: "unavailable"}[answer])


def test_applying_without_a_time_uses_the_clock(app, monkeypatch):
    def story(side: Side) -> Any:
        monkeypatch.setattr(side.apply, "now_utc_naive", lambda: NOW)
        made = side.born("common/a", "term")
        return lambda: side.apply.apply_change(db_session, made, actor=side.admin)
    (answered, _answer), left = tell(story)
    assert answered == "ok" and left["brain_objects"][0]["recorded_at"] == NOW


def test_a_night_sweep_waits_for_a_missing_end(app):
    """밤 쓸기(``fresh=False``)는 꼭 있어야 하는 연결의 끝이 없어도 멈추지 않고 기다리는 줄로 센다."""
    def story(side: Side) -> Any:
        side.make("common/new", "build_rule")
        owner = side.born("common/new", "build_rule", "link_to:applies_to:common/none", status="applied")
        return lambda: side.born_apply.run_born(db_session, db_session.get(BrainChange, owner), side.admin, now=NOW,
                                                actor_id=side.admin.id, as_import=False, auto=None, host=side.apply, fresh=False)
    (answered, answer), _left = tell(story)
    assert answered == "ok" and answer["waiting"] == 1


def test_documents_are_written_at_the_same_time(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """문서를 다시 쓸 때 넘기는 값(시각 · 결정한 사람 · 새 판)이 옛 코드와 같다."""
    def story(side: Side) -> Any:
        handed: list[dict[str, Any]] = []
        monkeypatch.setattr(side.apply, "sync_documents", lambda _s, change, **given: handed.append(
            {"key": change.item_key, **given}) or {})
        made = side.born("common/new", "build_rule")
        return lambda: (side.apply.apply_change(db_session, made, actor=side.admin, now=NOW), handed)[1]
    (answered, handed), _left = tell(story)
    assert answered == "ok" and [row["now"] for row in handed] == [NOW]


def test_a_dropped_line_is_gone_before_the_next_one(app: Any) -> None:
    """막혀서 버린 제안은 다음 줄을 보기 전에 지운다 — 기다리던 줄이 같은 연결이어도 앞의 것이 남아 보이지 않는다."""
    def story(side: Side) -> Any:
        side.make("common/term", "term")
        side.make("common/new", "spec")

        def stop(*_args: Any, **_kwargs: Any) -> Any:
            raise side.errors.BrainConflictError(3)
        host = types.SimpleNamespace(apply_change=stop, AutoLearn=side.apply.AutoLearn)
        side.born("common/term", "term", "link:uses:common/new", status="applied", decided_at=NOW, result_version=1)
        owner = side.born("common/new", "spec", "link_to:uses:common/term", status="applied")
        return lambda: side.born_apply.run_born(db_session, db_session.get(BrainChange, owner), side.admin, now=NOW,
                                                actor_id=side.admin.id, as_import=False, auto=None, host=host)
    (answered, answer), _left = tell(story)
    assert answered == "ok" and answer["dropped"] == 2
