"""딸린 연결 3차례(설계서 2026-12-11-born-links 5절) — 어긋남 · 신고 카드가 about 을 달고, 사진 길이 새 항목에도 연결을 싣는다.

합성 지식만(네트워크 0).
"""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain.apply import apply_change
from foms.services.brain.born_links import parse
from tests.support.assistant_paths import photo_learning, photo_rule_node
from tests.support.assistant_paths import photo_learning_prompt_INSTRUCTIONS as INSTRUCTIONS  # noqa: F401 — 모듈이 import 되는지만
from tests.domains.test_cs_photo_learning import ask, evidence, on, world  # noqa: F401 — fixture
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_weekly_fix import NOW
from tests.support.brain_support import agent_judge, create, person
from tests.support.cs_agent_fakes import FakeAnthropic, keys  # noqa: F401 — keys 는 fixture


def _about_count(start: str, end: str) -> int:
    return db_session.execute(select(func.count()).select_from(BrainLink).where(
        BrainLink.kind == "about", BrainLink.from_key == start, BrainLink.to_key == end,
        BrainLink.superseded_at.is_(None))).scalar()


def test_photo_learning_new_situation_carries_applies_to_for_the_picked_product(evidence):
    on()
    client = FakeAnthropic({"proposals": [ask(evidence, target_key="common/door-hinged")]})
    with agent_judge():
        photo_learning.run_photo_learning(db_session, now=NOW, client=client)
    db_session.expire_all()
    (made,) = db_session.scalars(select(BrainChange).where(BrainChange.op == "create",
                                                           BrainChange.proposed_by == "agent:cs_photo")).all()
    assert [line.ref() for line in parse(made.evidence)] == ["link_to:applies_to:common/door-hinged"]


def test_photo_learning_without_a_picked_product_adds_no_line(evidence):
    on()
    client = FakeAnthropic({"proposals": [ask(evidence)]})
    with agent_judge():
        photo_learning.run_photo_learning(db_session, now=NOW, client=client)
    db_session.expire_all()
    (made,) = db_session.scalars(select(BrainChange).where(BrainChange.op == "create",
                                                           BrainChange.proposed_by == "agent:cs_photo")).all()
    assert parse(made.evidence) == []


@pytest.fixture
def admin(app):
    admin = person(db_session, "born3_admin")
    create(db_session, admin, "product_line/synth-corner", item_type="product_line", name="합성 코너 제품")
    db_session.commit()
    return admin


def test_photo_rule_node_proposal_carries_product_links_and_they_go_in_with_the_node(admin):
    out = photo_rule_node.file_proposals(db_session, actor_id=admin.id, product_keys=["product_line/synth-corner"])
    db_session.commit()
    assert out["node"] == "filed"
    change = db_session.scalars(select(BrainChange).where(BrainChange.item_key == photo_rule_node.NODE_KEY)).one()
    assert [line.ref() for line in parse(change.evidence)] == ["link_to:applies_to:product_line/synth-corner"]
    apply_change(db_session, change.id, actor=admin, now=NOW)
    db_session.commit()
    assert db_session.execute(select(func.count()).select_from(BrainLink).where(
        BrainLink.kind == "applies_to", BrainLink.from_key == photo_rule_node.NODE_KEY,
        BrainLink.to_key == "product_line/synth-corner", BrainLink.superseded_at.is_(None))).scalar() == 1
