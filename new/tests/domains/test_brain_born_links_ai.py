"""딸린 연결 — AI 가 붙인 줄 · 되살리기 이력 · 옛 꼴 호환(설계서 2026-12-11-born-links 8절 3).

AI 가 붙인 줄(``@ai``)은 사람이 만들기를 승인해도 사람 없는 길로 넣는다 — 막히면 카드 없이 버린다. 합성 지식만(네트워크 0).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select, update

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain import learned
from foms.services.brain.apply import AUTO_LINK_KINDS, AUTO_PROPOSERS, apply_change
from foms.services.brain.born_links import (
    AI_PROPOSER, UNDONE_ACTION, ai_line, parse, revived, vet_links, vet_split)
from foms.services.brain.constants import OP_LINK_REMOVE
from foms.services.brain.proposals import Proposer, propose_create, propose_link
from foms.services.brain.store import current_link
from tests.support.brain_support import NOW, REASON, create, person, values

PROD, HIDDEN = "lahom/ai-product", "lahom/ai-hidden-product"


@pytest.fixture
def world(app):
    admin = person(db_session, "ai_born_admin")
    create(db_session, admin, PROD, name="합성 제품")
    create(db_session, admin, HIDDEN, name="합성 비공개 제품", visibility="admin")
    db_session.commit()
    return admin


def _spec(admin, key, evidence):
    return propose_create(db_session, key=key, brand="COMMON", layer="common", item_type="spec",
                          values=values(key.split("/")[-1]), reason=REASON, proposer=Proposer.user(admin.id),
                          evidence=evidence, now=NOW, known="")


def test_names_other_workers_rely_on():
    assert UNDONE_ACTION == learned.UNDONE and AI_PROPOSER in AUTO_PROPOSERS
    assert "applies_to" in AUTO_LINK_KINDS


def test_ai_line_round_trips_through_parse():
    text = ai_line("out", "applies_to", PROD)
    assert text == f"link_to:applies_to:{PROD}@ai"
    [line] = parse([text, f"link_to:applies_to:{PROD}"])  # 같은 줄은 먼저 나온 한 줄만
    assert line.ai and line.kind == "applies_to" and line.other == PROD and line.ref() == text
    assert ai_line("in", "applies_to", "lahom/ai-start") == "link:applies_to:lahom/ai-start@ai"
    assert not parse([f"link_to:applies_to:{PROD}"])[0].ai


def test_ai_line_goes_in_by_the_automatic_path_even_when_a_person_approves(world):
    made = _spec(world, "lahom/ai-spec", [ai_line("out", "applies_to", PROD)])
    apply_change(db_session, made.id, actor=world, now=NOW)
    assert current_link(db_session, "applies_to", "lahom/ai-spec", PROD) is not None
    child = db_session.execute(select(BrainChange).where(BrainChange.action == "born_link")).scalar_one()
    assert child.proposed_by == AI_PROPOSER and child.decided_by is None and child.status == "applied"


def test_ai_line_blocked_by_the_automatic_path_is_dropped_without_a_card(world):
    made = _spec(world, "lahom/ai-blocked-spec", [ai_line("out", "applies_to", HIDDEN)])  # 끝이 비공개라 사람 없는 길이 막는다
    apply_change(db_session, made.id, actor=world, now=NOW)
    assert current_link(db_session, "applies_to", "lahom/ai-blocked-spec", HIDDEN) is None
    assert not db_session.execute(select(BrainChange).where(BrainChange.action == "born_link")).first()
    plain = _spec(world, "lahom/ai-plain-spec", [f"link_to:applies_to:{HIDDEN}"])  # 사람이 붙인 줄은 그 사람이 승인한 것이라 들어간다
    apply_change(db_session, plain.id, actor=world, now=NOW)
    assert current_link(db_session, "applies_to", "lahom/ai-plain-spec", HIDDEN) is not None


def test_vet_links_keeps_its_two_value_shape_and_vet_split_hands_back_held_lines(world):
    links = [("out", "applies_to", PROD), ("out", "uses", PROD), ("out", "value_from", "calc:option/3:5"),
             ("out", "applies_to", "lahom/ai-nobody")]
    lines, dropped = vet_links(db_session, "lahom/ai-vet", "spec", links)
    assert lines == [f"link_to:applies_to:{PROD}"] and isinstance(dropped, int)
    carried, held, gone = vet_split(db_session, "lahom/ai-vet", "spec", links)
    assert [line.ref() for line in carried] == [f"link_to:applies_to:{PROD}"] and gone >= 1
    assert dropped == len(held) + gone


def test_revived_names_the_history_of_a_pair(world):
    assert revived(db_session, "applies_to", "lahom/ai-spec2", PROD) is None
    made = _spec(world, "lahom/ai-spec2", [f"link_to:applies_to:{PROD}"])
    apply_change(db_session, made.id, actor=world, now=NOW)
    gone = propose_link(db_session, op=OP_LINK_REMOVE, kind="applies_to", from_key="lahom/ai-spec2", to_key=PROD,
                        reason=REASON, proposer=Proposer.user(world.id), now=NOW, base_version=1)
    apply_change(db_session, gone.id, actor=world, now=NOW)
    assert revived(db_session, "applies_to", "lahom/ai-spec2", PROD) == "removed"
    later = _spec(world, "lahom/ai-spec3", [f"link_to:applies_to:{PROD}"])
    apply_change(db_session, later.id, actor=world, now=NOW)
    child = db_session.execute(select(BrainChange).where(
        BrainChange.action == "born_link", BrainChange.link_from == "lahom/ai-spec3")).scalar_one()
    db_session.execute(update(BrainLink).where(BrainLink.from_key == "lahom/ai-spec3").values(superseded_at=NOW))
    child.decided_action = UNDONE_ACTION
    db_session.flush()
    assert revived(db_session, "applies_to", "lahom/ai-spec3", PROD) == "undone"
    child.decided_action, child.status = None, "rejected"
    db_session.flush()
    assert revived(db_session, "applies_to", "lahom/ai-spec3", PROD) == "rejected"
    child.status = "open"
    db_session.flush()
    assert revived(db_session, "applies_to", "lahom/ai-spec3", PROD) == "open"
