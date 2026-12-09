"""밤 뒷길 — 그 밤 새로 생기거나 이름표가 바뀐(합친) 지식을 그 이름을 말하는 옛 지식에도 잇기(설계 글
``docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`` 4절 단계 4).

- 처음 끔 — 끄면 옛 지식을 보내지 않는다(예전 그대로) · 켜면 새 대상 · 합친 지식의 새 다른 이름을 말하는 옛 사실이 그 밤 같은 부르기에
  얹혀 같은 길(글자 맞춤 + AI → 7.2 조건)로 이어진다.
- 이미 이어진 짝 · 두 지식을 가리키는 이름은 뺀다 · 그 밤 새로 배운 지식이 먼저이고 남는 자리만 · 사람 근거 둘이 없는 옛 지식은 수만
  센다(보내지 않음) · 로그 줄은 숫자만.
합성 지식 · 가짜 학습 모델만(네트워크 0). 손님 글 · 직원 이름 · 금액 · 회사 지식 글 없음.
"""

from __future__ import annotations

import logging

from db import db_session
from foms.services.brain.proposals import Proposer, propose_update
from foms.services.brain.apply import apply_change
from foms.services.brain.store import current_link, current_object
from foms.services.cs_agent import handoff_learning_back as back
from foms.services.cs_agent import handoff_learning_link as link
from foms.services.cs_agent.handoff_learn_settings import AUTO_FIELD, BACK_FIELD, LINK_FIELD
from foms.services.cs_agent.settings import read_settings
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import on
from tests.domains.test_cs_learn_link import (  # noqa: F401 — world 는 fixture
    DAY, DOOR, FACT, LEARNED, answer, learned_item, ln, night, user_text, world,
)
from tests.support.brain_support import create, link as tie
from tests.support.cs_agent_fakes import FakeAnthropic, at, keys, naive  # noqa: F401 — keys 는 fixture

OLD, OLD_B = "lahom/handoff-synth-old", "lahom/handoff-synth-old-b"
NEW = "common/synth-new-door"
BEFORE = at(5, 1)  # 엿새 전 — 그 밤 몫이 아닌 옛 지식


def _old(admin, text, key=OLD):
    """엿새 전에 배운 사실(근거 사람 둘 — 에이전트 제안 근거 관문을 넘는다)."""
    return learned_item(admin, key, text, when=BEFORE, name=f"합성 옛 사실 {key[-1]}")


def _tonight_target(admin, key=NEW, name="합성 새 문짝"):
    create(db_session, admin, key, name=name, now=naive(LEARNED))
    db_session.commit()


def _all_on(**extra):
    on(**{LINK_FIELD: True, AUTO_FIELD: True, BACK_FIELD: True, **extra})


def _extend(picked=()):
    return back.extend(db_session, DAY, list(picked), cfg=read_settings(db_session, log=False), sent=frozenset(),
                       host=link)


def test_switch_off_no_back_sources(world):
    _old(world, "합성 새 문짝은 경첩으로 단다")
    _tonight_target(world)
    on(**{LINK_FIELD: True, AUTO_FIELD: True})  # 뒷길 끔(처음 값)
    assert read_settings(db_session, log=False).get(BACK_FIELD) is False
    client = FakeAnthropic(answer((OLD, ln("applies_to", NEW))))
    assert "link" not in night(client) and client.params == []  # 그 밤 새로 배운 지식이 없으면 부르지 않는다 — 예전 그대로
    assert _extend() == ([], {"back": 0, "back_held": 0})


def test_new_target_pulls_old_source_naming_it(world):
    _old(world, "합성 새 문짝은 경첩으로 단다")
    _tonight_target(world)
    _all_on()
    client = FakeAnthropic(answer((OLD, ln("applies_to", NEW))))
    counts = night(client)["link"]
    assert (counts["items"], counts["back"], counts["back_held"], counts["auto"], counts["proposed"]) == (1, 1, 0, 1, 0)
    assert f"[{OLD}]" in user_text(client.params[0])  # 옛 지식이 그 밤 부르기에 얹혔다
    tied = current_link(db_session, "applies_to", OLD, NEW)
    assert tied is not None and tied.human_approver_id is None  # 7.2 조건 다섯이 맞아 바로 — 'AI 가 배운 것'에서 뺄 수 있다


def test_merged_keep_new_alias_pulls_old_source(world):
    _old(world, "합성 큰 미닫이는 바퀴로 연다")
    row = current_object(db_session, DOOR)
    made = propose_update(db_session, key=DOOR, base_version=row.version, after={"payload": {"aliases": ["합성 큰 미닫이"]}},
                          reason="합성 합치기 다른 이름", proposer=Proposer.user(world.id), now=naive(LEARNED), known="")
    apply_change(db_session, made.id, actor=world, now=naive(LEARNED))  # 합치기 남길 지식 — 다른 이름이 더해짐
    db_session.commit()
    _all_on()
    picked, counts = _extend()
    assert [r.item_key for r in picked] == [OLD] and counts == {"back": 1, "back_held": 0}


def test_linked_or_shared_name_skipped(world):
    _old(world, "합성 새 문짝은 경첩으로 단다")
    _old(world, "합성 쌍둥이 문은 두 짝이다", key=OLD_B)
    _tonight_target(world)
    _tonight_target(world, key="common/synth-twin-a", name="합성 쌍둥이 문")
    _tonight_target(world, key="common/synth-twin-b", name="합성 쌍둥이 문")  # 이름이 둘을 가리킨다
    tie(db_session, world, "applies_to", OLD, NEW)  # 이미 이어진 짝
    db_session.commit()
    _all_on()
    assert _extend() == ([], {"back": 0, "back_held": 0})


def test_today_sources_first_back_fills_room_only(world, monkeypatch):
    tonight = learned_item(world, FACT, "합성 오늘 배운 글")
    _old(world, "합성 새 문짝은 경첩으로 단다")
    _old(world, "합성 새 문짝은 문틀에 단다", key=OLD_B)
    _tonight_target(world)
    _all_on()
    monkeypatch.setattr(link, "MAX_ITEMS", 1)
    assert [r.item_key for r in _extend([tonight])[0]] == [FACT]  # 자리가 없으면 옛 지식은 안 얹는다
    monkeypatch.setattr(link, "MAX_ITEMS", 20)
    monkeypatch.setattr(back, "BACK_ITEMS", 1)
    picked, counts = _extend([tonight])
    assert [r.item_key for r in picked][0] == FACT and len(picked) == 2 and counts["back"] == 1  # 그 밤 몫이 먼저


def test_back_source_without_two_people_counted_not_filed(world):
    create(db_session, world, "lahom/handoff-synth-person", item_type="build_rule", brand="LAHOM", name="합성 사람 규칙",
           text="합성 새 문짝은 경첩 둘로 단다", now=naive(BEFORE))  # 사람이 만든 판 — 근거 사람 둘 없음
    _tonight_target(world)
    _all_on()
    assert _extend() == ([], {"back": 0, "back_held": 1})
    client = FakeAnthropic({"items": []})
    assert "link" not in night(client) and client.params == []  # 보내지 않는다(돈 0)


def test_log_line_has_back_counts(world, caplog):
    _old(world, "합성 새 문짝은 경첩으로 단다")
    _tonight_target(world)
    _all_on()
    caplog.set_level(logging.INFO, logger=link.logger.name)
    night(FakeAnthropic({"items": []}))
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("[CS 붙이기]"))
    assert line.endswith(" back=1 back_held=0 orphan=0 orphan_held=0")
    assert OLD not in line and NEW not in line and "합성" not in line  # 숫자 · 코드만(글 · 키 없음)
