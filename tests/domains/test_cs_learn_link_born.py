"""밤 이어 붙이기 시작 넓히기(설계 글 ``docs/specs/2026-12-11-born-links_SPEC.md`` 3절 · 5절 4단계) — 승인을 기다리는 만들기 카드도
시작으로 받아 딸린 줄(``link_to:``)로 붙이고, 학습 에이전트가 아닌 에이전트 · 자료 들이기가 만든 지식도 같은 길로 잇는다.

합성 지식 · 가짜 학습 모델만(네트워크 0). 글 · 이름은 합성이다.
"""

from __future__ import annotations

import datetime

from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.apply import apply_change
from foms.services.brain.born_links import OUT, parse
from foms.services.brain.constants import MERGE_ACTION
from foms.services.brain.proposals import IMPORT_PROPOSER, Proposer, propose_create
from foms.services.brain.store import current_link
from foms.services.cs_agent import handoff_learning as hl
from foms.services.cs_agent import handoff_learning_link as link
from foms.services.cs_agent import handoff_learning_orphans as orph
from foms.services.cs_agent.handoff_learn_settings import AUTO_FIELD, LINK_FIELD
from foms.services.cs_agent.handoff_learning_gates import AGENT, _doc_values
from foms.services.cs_agent.settings import read_settings
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_learning import on
from tests.domains.test_cs_learn_link import (  # noqa: F401 — world 는 fixture
    DAY, DOOR, EVIDENCE, NIGHT, STEP, answer, learned_item, ln, world,
)
from tests.support.brain_support import REASON, agent_judge, values
from tests.support.cs_agent_fakes import FakeAnthropic, at, keys, naive  # noqa: F401 — keys 는 fixture

KEY = "lahom/handoff-synth-open"
TEXT = "합성 여닫이문은 문짝을 경첩으로 단다"
SPEC = "lahom/synth-spec-wide"
WHEN = at(11, 1)


def open_create(key=KEY, text=TEXT, *, item_type="fact", proposer=None, evidence=EVIDENCE, action="propose_create",
                links=()):
    """승인을 기다리는(열린) 만들기 카드 — 학습 에이전트가 냈으나 반영하지 않은 것."""
    name = f"합성 열린 지식 {key[-1]}"
    if item_type in ("fact", "policy"):
        layer, vals = "common", _doc_values(item_type, name, text, key.split("/", 1)[1], "2026-11-11")
    else:
        layer = "common"
        vals = values(name, text=text, evidence_kind="case")
    with agent_judge():
        return propose_create(db_session, key=key, brand="LAHOM", layer=layer, item_type=item_type, values=vals,
                              reason=REASON, proposer=proposer or Proposer.agent_named(AGENT), evidence=evidence,
                              now=naive(WHEN), known="", action=action, links=links)


def run(client, *, day=DAY, now=NIGHT):
    return link.run_link(db_session, day, now=now, cfg=read_settings(db_session, log=False), host=hl, client=client)


def card(change_id):
    db_session.expire_all()
    return db_session.get(BrainChange, change_id)


def born_of(change_id):
    return [(line.kind, line.other) for line in parse(card(change_id).evidence) if line.direction == OUT]


def link_cards():
    db_session.expire_all()
    return list(db_session.scalars(select(BrainChange).where(BrainChange.op == "link_add")))


# ── 열린 만들기 카드가 시작이 된다 ─────────────────────────────────────────
def test_open_create_gets_the_obvious_link_as_a_born_line_and_approval_puts_it_in(world):
    made = open_create()
    db_session.commit()
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((KEY, ln("applies_to", DOOR))))
    counts = run(client)
    assert (counts["items"], counts["open"], counts["born"], counts["auto"], counts["proposed"], counts["dropped"]) == (
        1, 1, 1, 0, 0, {})
    assert len(client.params) == 1  # 부르기 한 번
    assert born_of(made.id) == [("applies_to", DOOR)] and card(made.id).status == "open"
    assert link_cards() == [] and current_link(db_session, "applies_to", KEY, DOOR) is None  # 새 잇기 카드를 만들지 않는다
    apply_change(db_session, made.id, actor=world, now=naive(NIGHT))  # 사장님이 만들기를 승인하면 같이 들어간다
    db_session.commit()
    assert current_link(db_session, "applies_to", KEY, DOOR) is not None


def test_only_links_the_auto_path_would_have_put_in_are_attached(world):
    open_create(KEY, "합성 문짝은 경첩으로 단다")  # 글에 상대 이름이 없다 — AI 말만
    open_create("lahom/handoff-synth-open-b", "합성 여닫이문은 합성 실측 방문 때 잰다")  # 공정 단계는 늘 사람이
    db_session.commit()
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    raw = answer((KEY, ln("applies_to", DOOR)), ("lahom/handoff-synth-open-b", ln("at_step", STEP)))
    counts = run(FakeAnthropic(raw))
    assert (counts["born"], counts["proposed"], counts["auto"]) == (0, 0, 0)
    assert counts["dropped"]["born_held"] >= 2 and link_cards() == []


def test_with_auto_apply_off_nothing_is_attached(world):
    made = open_create()
    db_session.commit()
    on(**{LINK_FIELD: True})  # '배운 것 바로 반영' 끔
    counts = run(FakeAnthropic(answer((KEY, ln("applies_to", DOOR)))))
    assert counts["born"] == 0 and born_of(made.id) == []


def test_card_changed_while_the_model_was_answering_is_left_alone(world, monkeypatch):
    made = open_create()
    db_session.commit()
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    real = link.lp.raw_items

    def answered_late(response):  # 모델이 답하는 사이 누가 그 카드를 보고 근거를 더했다
        change = db_session.get(BrainChange, made.id)
        change.evidence = [*change.evidence, "staff:mgr-2"]
        db_session.commit()
        return real(response)

    monkeypatch.setattr(link.lp, "raw_items", answered_late)
    counts = run(FakeAnthropic(answer((KEY, ln("applies_to", DOOR)))))
    assert counts["born"] == 0 and counts["dropped"] == {"born_changed": 1}
    assert born_of(made.id) == [] and "staff:mgr-2" in card(made.id).evidence


def test_card_decided_while_the_model_was_answering_is_left_alone(world, monkeypatch):
    made = open_create()
    db_session.commit()
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    real = link.lp.raw_items

    def answered_late(response):  # 그 사이 사장님이 승인했다
        apply_change(db_session, made.id, actor=world, now=naive(NIGHT))
        db_session.commit()
        return real(response)

    monkeypatch.setattr(link.lp, "raw_items", answered_late)
    counts = run(FakeAnthropic(answer((KEY, ln("applies_to", DOOR)))))
    assert counts["born"] == 0 and counts["dropped"] == {"born_gone": 1}
    assert current_link(db_session, "applies_to", KEY, DOOR) is None


def test_asked_card_is_not_asked_again_within_14_days_and_a_card_with_lines_is_not_sent(world):
    made = open_create()
    db_session.commit()
    today = datetime.date.fromisoformat(DAY)
    assert [s.item_key for s in link.open_sources(db_session, DAY, frozenset(), limit=10)] == [KEY]
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic({"items": []})
    assert run(client)["open"] == 1
    assert KEY in orph.asked_days(db_session, today)  # 물은 날이 남는다
    assert link.open_sources(db_session, DAY, frozenset(), limit=10) == []
    later = (today + datetime.timedelta(days=orph.ASK_EVERY)).isoformat()
    assert [s.item_key for s in link.open_sources(db_session, later, frozenset(), limit=10)] == [KEY]
    row = db_session.get(BrainChange, made.id)  # 이미 딸린 줄이 있는 카드는 묻지 않는다
    row.evidence = [*row.evidence, f"link_to:applies_to:{DOOR}"]
    db_session.commit()
    assert link.open_sources(db_session, later, frozenset(), limit=10) == []


def test_cards_that_cannot_carry_lines_or_are_outside_the_range_are_not_picked(world):
    open_create("lahom/handoff-synth-open-a")
    open_create("lahom/handoff-synth-open-i", proposer=IMPORT_PROPOSER, evidence=["import:synth-file"])  # 자료 들이기
    open_create("lahom/handoff-synth-open-m", action=MERGE_ACTION)  # 합치기
    open_create("lahom/handoff-synth-open-p", item_type="policy")
    db_session.commit()
    picked = [s.item_key for s in link.open_sources(db_session, DAY, frozenset(), limit=10)]
    assert sorted(picked) == ["lahom/handoff-synth-open-a", "lahom/handoff-synth-open-p"]
    assert [s.item_key for s in link.open_sources(db_session, DAY, frozenset(), limit=1)] == ["lahom/handoff-synth-open-p"]
    assert link.open_sources(db_session, DAY, frozenset(), limit=0) == []
    assert link.open_sources(db_session, "2026-12-30", frozenset(), limit=10) == []  # 14일 넘게 묵은 카드는 아니다


def test_the_shared_filter_still_drops_bad_targets_for_open_cards(world):
    open_create()
    db_session.commit()
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    raw = answer((KEY, ln("applies_to", "common/none"), ln("applies_to", KEY), ln("applies_to", DOOR),
                  ln("applies_to", DOOR)))
    counts = run(FakeAnthropic(raw))
    assert counts["born"] == 1 and counts["dropped"] == {"repeat": 1, "self": 1, "unknown": 1}


def test_a_line_already_on_the_card_is_counted_as_existing(world):
    made = open_create(links=[(OUT, "applies_to", DOOR)])
    db_session.commit()
    assert born_of(made.id) == [("applies_to", DOOR)]
    source = link.OpenSource(card(made.id))
    assert link.check_target(db_session, source, "applies_to", DOOR, datetime.date.fromisoformat(DAY))[0] == "exists"
    assert link.open_sources(db_session, DAY, frozenset(), limit=10) == []  # 이미 줄이 있는 카드는 보내지 않는다


# ── 시작을 넓힌 길(다른 에이전트 · 자료 들이기) ────────────────────────────
def _wide(admin, key, text, *, proposer, evidence):
    with agent_judge():
        change = propose_create(db_session, key=key, brand="LAHOM", layer="common", item_type="spec",
                                values=values(f"합성 규격 {key[-1]}", text=text), reason=REASON, proposer=proposer,
                                evidence=evidence, now=naive(WHEN), known="")
    apply_change(db_session, change.id, actor=admin, now=naive(WHEN))
    db_session.commit()
    return change


def test_items_made_by_other_agents_and_import_are_seen_and_the_thin_ones_are_held(world):
    _wide(world, SPEC, "합성 여닫이문 규격은 이렇다", proposer=Proposer.agent_named("brain_cq"), evidence=EVIDENCE)
    _wide(world, "lahom/synth-spec-import", "합성 여닫이문 다른 규격", proposer=IMPORT_PROPOSER, evidence=["import:synth-file"])
    assert [r.item_key for r in link.night_sources(db_session, DAY, frozenset())] == []  # 학습 에이전트 몫은 그대로
    rows, held = link.wide_sources(db_session, DAY, frozenset(), limit=10)
    assert ([r.item_key for r in rows], held) == ([SPEC], 1)  # 사람 근거가 둘이 안 되는 것은 보내지 않고 센다
    assert link.wide_sources(db_session, DAY, frozenset(), limit=0) == ([], 0)
    assert link.wide_sources(db_session, "2026-11-20", frozenset(), limit=10) == ([], 0)  # 그 밤에 생긴 것만
    assert link.wide_sources(db_session, DAY, frozenset({link._mark(rows[0])}), limit=10) == ([], 1)  # noqa: SLF001


def test_a_widened_item_is_linked_through_the_same_path(world):
    _wide(world, SPEC, "합성 여닫이문 규격은 이렇다", proposer=Proposer.agent_named("brain_cq"), evidence=EVIDENCE)
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic(answer((SPEC, ln("applies_to", DOOR))))
    counts = run(client)
    assert (counts["wide"], counts["wide_held"], counts["items"], counts["auto"]) == (1, 0, 1, 1)
    assert current_link(db_session, "applies_to", SPEC, DOOR) is not None  # 규격 → 제품 : 바로 들어가는 짝


def test_widened_types_are_a_superset_and_do_not_touch_the_old_set():
    assert link.SOURCE_TYPES == ("fact", "policy", "situation", "build_rule")
    assert set(link.SOURCE_TYPES) < set(link.WIDE_TYPES) and "price_rule" not in link.WIDE_TYPES
    assert link.MAX_ITEMS == 20 and link.WIDE_ITEMS + link.OPEN_ITEMS <= link.MAX_ITEMS  # 한 번 부르기 몫은 그대로


def test_learning_agent_items_keep_their_place_before_the_widened_ones(world):
    learned_item(world, "lahom/handoff-synth-a", "합성 사실 글")
    _wide(world, SPEC, "합성 여닫이문 규격은 이렇다", proposer=Proposer.agent_named("brain_cq"), evidence=EVIDENCE)
    open_create()
    db_session.commit()
    on(**{LINK_FIELD: True, AUTO_FIELD: True})
    client = FakeAnthropic({"items": []})
    counts = run(client)
    assert (counts["items"], counts["wide"], counts["open"]) == (3, 1, 1) and len(client.params) == 1  # 부르기는 한 번
    sent = client.params[0]["messages"][0]["content"][-1]["text"].split(link.lp.SOURCE_HEAD + "\n", 1)[1]
    assert [sent.index(k) for k in ("lahom/handoff-synth-a", SPEC, KEY)] == sorted(
        sent.index(k) for k in ("lahom/handoff-synth-a", SPEC, KEY))  # 학습 → 넓힌 길 → 승인 대기 차례


def test_born_lines_in_a_card_are_not_copied_as_evidence_of_a_link_proposal(world):
    made = open_create(links=[(OUT, "applies_to", DOOR)])
    db_session.commit()
    source = link.OpenSource(card(made.id))
    assert all(not e.startswith("link") for e in link.source_evidence(db_session, [source])[KEY])
    assert any(e.startswith("link_to:") for e in source.evidence)


def test_off_by_default_open_cards_are_never_read(world):
    open_create()
    db_session.commit()
    client = FakeAnthropic({"items": []})
    assert run(client) == {"off": "link_off"} and client.params == []
