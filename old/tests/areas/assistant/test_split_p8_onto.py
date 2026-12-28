"""이름으로 물건 찾기와 줄 넓히기가 옛것과 새것에서 같은 답을 내는지 견준다."""

from __future__ import annotations

import datetime
import random
from types import SimpleNamespace

import pytest

from db import db_session
from foms.areas.assistant.service.onto import find as new_find
from foms.areas.assistant.service.onto import follow as new_follow
from foms.areas.assistant.service.onto import wide as new_wide
from foms.services.cs_agent import onto_find as old_find
from foms.services.cs_agent import onto_follow as old_follow
from foms.services.cs_agent import onto_wide as old_wide
from tests.areas.assistant.old_and_new import outcome
from tests.domains.test_cs_onto_follow import BOTH, world  # noqa: F401 — fixture
from tests.domains.test_cs_onto_graph import DAY

SIDES = [SimpleNamespace(find=old_find, follow=old_follow, wide=old_wide),
         SimpleNamespace(find=new_find, follow=new_follow, wide=new_wide)]
KINDS = ["product_line", "option", "process_step", "situation"]
RULE_KINDS = ["policy", "spec", "fact", "build_rule", "situation"]


def test_names_inside_longer_words_and_overlaps_are_treated_the_same():
    dice, pieces = random.Random(8), ["ab", "a", "b1", "장", "합성", "문", " ", "A"]
    found = 0
    for _ in range(3000):
        rows = [(f"k{n}", "".join(dice.choices(pieces, k=dice.randint(1, 3))),
                 dice.choice([None, {}, {"aliases": ["".join(dice.choices(pieces, k=2))]}])) for n in range(dice.randint(0, 12))]
        texts = ["".join(dice.choices(pieces, k=dice.randint(0, 14))) for _ in range(dice.randint(0, 3))]
        old, new = [side.find.matches(rows, texts) for side in SIDES]
        assert old == new, (rows, texts)
        found += len(old)
    assert found > 1500


class NoDatabase:
    """DB 를 읽으면 시험이 넘어지는 세션."""

    def execute(self, *_args):
        pytest.fail("빈 글인데 DB 를 읽었다")


@pytest.mark.parametrize("texts, extra", [([], []), (["", "  "], ["\n"])])
def test_blank_words_never_reach_the_database(texts, extra):
    for side in SIDES:
        for search in (side.find.find_items, side.follow.follow_items):
            assert search(NoDatabase(), texts, brand="LAHOM", day=DAY, extra=extra) == []


@pytest.mark.parametrize("brand", ["LAHOM", "HAUD"])
@pytest.mark.parametrize("texts, extra", [
    (["합성장 합성 손잡이 문의요"], []), ([BOTH], []), (["안녕하세요"], []), (["안녕하세요"], ["합성장"]),
    (["승강기가 없는데 실측 언제 오나요", "합성 붙박이요"], ["합성 조명"]), (["합성 옛옵션 합성 비밀옵션 하우드 합성옵션"], []),
])
def test_the_same_things_are_found_in_the_same_rows(world, texts, extra, brand):  # noqa: F811
    for part, name in (("find", "find_items"), ("follow", "follow_items")):
        old, new = [outcome(getattr(getattr(side, part), name), db_session, texts, brand=brand, day=DAY, extra=extra)
                    for side in SIDES]
        assert old == new
        assert old[0] == "답"
        if brand == "LAHOM" and texts == [BOTH]:
            assert old[1][1]


def _widened(monkeypatch, side, seed):
    """제비뽑기로 만든 물건과 링크를 넓힌 답. 줄마다 부른 링크 읽기의 갈래 · 끝도 함께 돌려준다."""
    dice, asked = random.Random(seed), []

    def rule(role=""):
        return side.find.OntoRule(f"r{dice.randint(0, 14)}", "", dice.choice(RULE_KINDS), "이름", dice.randint(0, 5), role)

    def linked(_session, kind, ends, **how):
        asked.append((kind, list(ends), how["types"], how["brand"], how["day"]))
        return [(end, rule()) for end in ends for _ in range(dice.randint(0, 3))]

    monkeypatch.setattr(side.wide, "_linked", linked)
    hits = [side.find.OntoHit(f"h{n}", dice.choice(KINDS), "물건", {},
                              tuple(rule(dice.choice(["", "", "", "requires", "to"])) for _ in range(dice.randint(0, 11))))
            for n in range(dice.randint(0, 4))]
    return outcome(side.wide.widen, None, hits, brand="LAHOM", day=datetime.date(2026, 11, 2)), asked


def test_lines_are_widened_and_cut_the_same(monkeypatch):
    full = 0
    for seed in range(1500):
        old, new = [_widened(monkeypatch, side, seed) for side in SIDES]
        assert old == new, seed
        full += sum(len(hit[1]["rules"][1]) == 8 for hit in old[0][1][1])
    assert full > 500
