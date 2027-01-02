"""알림의 사실 칸 검사 · 휴대폰 글 · 환경변수로 바꾸는 값이 옛 함수와 똑같은지 본다."""

import itertools
import logging

import pytest

from foms.areas.notify.schemas import escalation_rules, facts as new_facts, push_rules, push_text as new_text
from foms.services.notifications import escalation, facts as old_facts, push_sender, push_text as old_text
from foms.services.notifications.link_target import KNOWN_TYPES

VALUES = [
    None, True, False, 0, 1, 4, 10, 11, -1, 2.0, "", " ", "홍길동", "  홍길동  ", "가" * 30, "a" * 64, "a" * 65, "가" * 81, "줄\n바꿈",
    "2026-03-02", "2026-02-30", "2026-3-2", "2026-03", "2026-13", "new.abc-1", "new abc", "DRAWING_REVISION", "drawing", "A" * 41,
    [], [1, 2], (1, 2), [0], [True], ["1"], list(range(1, 21)), list(range(1, 22)), ["치수", "색상"], ("품목",), ["가격"], {"a": 1},
]
KINDS = sorted(KNOWN_TYPES | {"PRODUCTION_FLOOR_STOP_DATE", "NOT_A_KIND", ""})
FACTS = [
    None, "글", {}, {"date_from": "2026-03-02", "date_to": "2026-03-09"}, {"date_to": "2026-03-09"}, {"date_from": "2026-03-02"},
    {"date": "2026-03-05"}, {"sheets": [1, 2]}, {"sheets": [1, 2, 3, 4], "owner_name": "홍길동"}, {"actor_name": "김철수"},
    {"count": 3, "minutes": 5, "source_type": "DRAWING_REVISION"}, {"count": 1, "fields": ["치수", "색상"]},
    *({"kind": kind, "date_to": "2026-03-09", "sheets": [2], "actor_name": "이영희"} for kind in old_facts.FACT_KINDS),
]
TITLES = [None, "", "[생산] 도면 바뀜 — 문", "[생산] 품목 취소 — 문", "도면 바로 반영 — 문", "반품 요청 — 문", "교환 요청 — 문",
          "직권취소 — 문", "지방 도면을 못 보냈습니다"]


def _answer(call, *args, **fields):
    try:
        return call(*args, **fields)
    except ValueError as exc:
        return "ValueError", str(exc)


@pytest.mark.parametrize("key", [*old_facts.ALLOWED_KEYS, "모르는칸"])
def test_every_box_takes_the_same_values(key, caplog):
    for value in VALUES:
        before, after = (_answer(module.make_facts, "escalated", **{key: value}) for module in (old_facts, new_facts))
        assert (after, repr(after)) == (before, repr(before)), value
        told = []
        for module in (old_facts, new_facts):
            caplog.clear()
            with caplog.at_level(logging.WARNING):
                answer = module.safe_facts("escalated", **{key: value})
            told.append((answer, [(r.name, r.levelname, r.getMessage(), str(r.exc_info[1])) for r in caplog.records]))
        assert told[0] == told[1], value


def test_unknown_kind():
    seen = [_answer(module.make_facts, "없는 종류", count=1) for module in (old_facts, new_facts)]
    assert seen[0] == seen[1] == ("ValueError", "모르는 kind: '없는 종류'")


@pytest.mark.parametrize("ntype", KINDS)
def test_text_of_every_kind(ntype):
    for title, facts in itertools.product(TITLES, FACTS):
        assert new_text.resolve(ntype, title, facts) == old_text.resolve(ntype, title, facts), (title, facts)


def test_kinds_have_their_own_text():
    assert new_text.resolve("SHIPMENT_ORDER_CHANGED", "", {"date_from": "2026-03-02", "date_to": "2026-03-09"}) == (
        "시공일 변경", "3/2 → 3/9")
    assert new_text.resolve("NOT_A_KIND") == ("새 알림", "확인이 필요한 새 알림이 있습니다.")


@pytest.mark.parametrize("value", [None, "", "  ", " 7 ", "0", "-3", "abc", "1.5", "a, b ,,C", " , "])
def test_settings_read_the_same(monkeypatch, value):
    for name in ("FOMS_ESCALATION_MINUTES", "FOMS_ESCALATION_EXEMPT_TYPES", "FOMS_PUSH_P1_TYPES"):
        monkeypatch.delenv(name, raising=False)
        if value is not None:
            monkeypatch.setenv(name, value)
    assert escalation_rules._stage_minutes() == escalation._stage_minutes()
    assert escalation_rules._exempt_types() == escalation._exempt_types()
    assert push_rules._p1_types() == push_sender._p1_types()
    assert [push_rules._should_push_type(kind, False) for kind in KINDS] == [
        push_sender._should_push_type(kind, False) for kind in KINDS]
