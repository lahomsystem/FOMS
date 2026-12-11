"""딸린 연결(설계 글 ``docs/specs/2026-12-11-born-links_SPEC.md`` 5절 1단계) — 만들기 제안이 제 연결을 근거 줄로 싣고, 반영 때 같은 저장점에서 넣는다.

- 만들기 승인 한 번이 나가는 연결 · 들어오는 연결을 함께 넣는다.
- 끝이 늦게 생기면 그때 넣는다(반대 차례도 같다) · 다시 돌려도 겹치지 않는다.
- 허용 짝 밖 · 자기 자신 · 없는 끝은 제안을 낼 때 버린다 · 근거 관문 셈은 그대로다.
- 꼭 있어야 하는 연결(제작 조건의 적용 제품)이 못 들어가면 만들기도 되돌아간다.
- 사람 없는 길: 정한 종류 밖 ``broader`` 는 카드로 남고, 옵션 → 묶음 ``broader`` 는 바로 들어간다.
- 지우면 딸린 연결도 함께 닫힌다.
합성 지식만(네트워크 0).
"""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain import apply as engine
from foms.services.brain import born_apply
from foms.services.brain.ai_gates import sources
from foms.services.brain.apply import AutoLearn, apply_change, reject_change
from foms.services.brain.born_links import group_broader, parse
from foms.services.brain.constants import REJECT_CODES
from foms.services.brain.errors import BrainPermissionError, BrainRetiredError, BrainTargetError
from foms.services.brain.proposals import Proposer, propose_create, propose_delete, propose_retire
from foms.services.brain.store import current_link, current_object
from tests.support.brain_support import NOW, REASON, TWO_SOURCES, agent_judge, create, person, values

PROD, POLICY, RULE = "lahom/born-product", "lahom/born-policy", "lahom/born-rule"
GROUP = "option/group-doors"
OPTION_PART = {"category": "문", "option_kind": "part"}
AGENT = Proposer.agent_named("cs_handoff_learning")


@pytest.fixture
def world(app):
    admin = person(db_session, "born_admin")
    create(db_session, admin, PROD, name="합성 제품")
    create(db_session, admin, "lahom/born-prod-b", name="합성 제품 둘")
    create(db_session, admin, RULE, item_type="build_rule", name="합성 제작 조건")
    create(db_session, admin, "lahom/born-rule-b", item_type="build_rule", name="합성 제작 조건 둘")
    db_session.commit()
    return admin


def _propose(admin, key, *, links=(), item_type="spec", evidence=(), proposer=None, **vals):
    return propose_create(db_session, key=key, brand="COMMON", layer="common", item_type=item_type,
                          values=values(vals.pop("name", key.split("/")[-1]), **vals), reason=REASON,
                          proposer=proposer or Proposer.user(admin.id), evidence=evidence, links=links, now=NOW,
                          known="")


def _born(kind, start, end):
    return db_session.execute(select(func.count()).select_from(BrainLink).where(
        BrainLink.kind == kind, BrainLink.from_key == start, BrainLink.to_key == end,
        BrainLink.superseded_at.is_(None))).scalar()


def test_one_approval_puts_in_both_outgoing_and_incoming_links(world):
    made = _propose(world, "option/born-both", item_type="option", payload=OPTION_PART,
                    links=[("in", "applies_to", RULE), ("in", "applies_to", "lahom/born-rule-b")])
    assert [line.ref() for line in parse(made.evidence)] == [f"link:applies_to:{RULE}", "link:applies_to:lahom/born-rule-b"]
    apply_change(db_session, made.id, actor=world, now=NOW)
    assert _born("applies_to", RULE, "option/born-both") == 1 and _born("applies_to", "lahom/born-rule-b", "option/born-both") == 1
    spec = _propose(world, "lahom/born-spec", links=[("out", "applies_to", PROD)])
    apply_change(db_session, spec.id, actor=world, now=NOW)
    assert _born("applies_to", "lahom/born-spec", PROD) == 1
    kids = db_session.execute(select(BrainChange).where(BrainChange.action == "born_link")).scalars().all()
    assert len(kids) == 3 and all(k.status == "applied" and k.decided_action == "born" for k in kids)
    assert {tuple(k.evidence) for k in kids} == {(f"born_of:{made.id}",), (f"born_of:{spec.id}",)}


def test_born_lines_do_not_change_evidence_gate_count(world):
    plain = _propose(world, "lahom/born-plain", evidence=["staff:7"])
    lined = _propose(world, "lahom/born-lined", evidence=["staff:7"], links=[("out", "applies_to", PROD)])
    assert len(lined.evidence) == len(plain.evidence) + 1
    assert sources(lined.evidence) == sources(plain.evidence) == {"staff:7"}


def test_target_created_later_gets_the_link_then(world):
    wait = "lahom/born-later-product"
    target = _propose(world, wait, item_type="product_line")  # 아직 열린 만들기 제안
    rule = _propose(world, "lahom/born-wait-rule", links=[("out", "applies_to", wait)])  # 규격 — 꼭 있어야 하는 연결이 아니다
    assert f"link_to:applies_to:{wait}" in rule.evidence  # 열린 만들기 제안이 있는 끝이라 줄이 남는다
    apply_change(db_session, rule.id, actor=world, now=NOW)
    assert current_object(db_session, "lahom/born-wait-rule") is not None
    assert _born("applies_to", "lahom/born-wait-rule", wait) == 0  # 끝이 아직 없어 기다린다(실패 아님)
    apply_change(db_session, target.id, actor=world, now=NOW)
    assert _born("applies_to", "lahom/born-wait-rule", wait) == 1


def test_mandatory_link_to_a_target_only_proposed_blocks_the_create_until_target_is_approved(world):
    wait = "lahom/born-must-product"
    target = _propose(world, wait, item_type="product_line")
    rule = _propose(world, "lahom/born-must-wait-rule", item_type="build_rule", links=[("out", "applies_to", wait)])
    assert f"link_to:applies_to:{wait}" in rule.evidence  # 제안 때는 받아 둔다
    db_session.commit()
    with pytest.raises(BrainTargetError, match=f"이어질 대상\\('{wait}'\\)을 먼저 승인해 주세요"):
        apply_change(db_session, rule.id, actor=world, now=NOW)
    db_session.rollback()
    assert current_object(db_session, "lahom/born-must-wait-rule") is None
    apply_change(db_session, target.id, actor=world, now=NOW)
    apply_change(db_session, rule.id, actor=world, now=NOW)
    assert _born("applies_to", "lahom/born-must-wait-rule", wait) == 1


def test_target_created_first_then_owner_links_at_its_own_apply(world):
    wait = "lahom/born-first-product"
    target = _propose(world, wait, item_type="product_line")
    rule = _propose(world, "lahom/born-second-rule", item_type="build_rule", links=[("out", "applies_to", wait)])
    apply_change(db_session, target.id, actor=world, now=NOW)
    apply_change(db_session, rule.id, actor=world, now=NOW)
    assert _born("applies_to", "lahom/born-second-rule", wait) == 1


def test_incoming_link_waits_for_start_that_comes_later(world):
    start = "lahom/born-later-rule"
    start_change = _propose(world, start, item_type="build_rule")
    product = _propose(world, "lahom/born-in-product", item_type="product_line", links=[("in", "applies_to", start)])
    apply_change(db_session, product.id, actor=world, now=NOW)
    assert _born("applies_to", start, "lahom/born-in-product") == 0
    apply_change(db_session, start_change.id, actor=world, now=NOW)
    assert _born("applies_to", start, "lahom/born-in-product") == 1


def test_disallowed_pairs_are_dropped_when_proposing(world):
    made = _propose(world, "lahom/born-drop", links=[
        ("out", "broader", PROD),  # 같은 유형끼리만(규격 → 제품 아님)
        ("out", "applies_to", "lahom/born-nobody"),  # 끝이 없고 열린 만들기 제안도 없음
        ("out", "applies_to", "lahom/born-drop"),  # 자기 자신
        ("out", "applies_to", "Bad Key"),  # 꼴 틀림
        ("sideways", "applies_to", PROD), ("out", "no_such_kind", PROD),
        ("out", "applies_to", PROD), ("out", "applies_to", PROD)])  # 마지막 둘은 같은 줄 — 한 번만
    assert [line.ref() for line in parse(made.evidence)] == [f"link_to:applies_to:{PROD}"]
    assert made.born_dropped == 6


def test_mandatory_link_that_cannot_go_in_rolls_back_the_create(world):
    made = _propose(world, "lahom/born-must", item_type="build_rule", links=[("out", "applies_to", PROD)])
    head = current_object(db_session, PROD)
    retire = propose_retire(db_session, key=PROD, base_version=head.version, reason=REASON,
                            proposer=Proposer.user(world.id), now=NOW)
    apply_change(db_session, retire.id, actor=world, now=NOW)  # 그 사이 끝이 은퇴
    with pytest.raises(BrainRetiredError):
        apply_change(db_session, made.id, actor=world, now=NOW)
    db_session.refresh(made)
    assert current_object(db_session, "lahom/born-must") is None and made.status == "open"
    assert _born("applies_to", "lahom/born-must", PROD) == 0


def test_optional_link_that_cannot_go_in_keeps_the_create(world):
    made = _propose(world, "lahom/born-soft", links=[("out", "applies_to", PROD)])  # 규격 → 제품은 꼭 있어야 하는 짝이 아니다
    head = current_object(db_session, PROD)
    apply_change(db_session, propose_retire(db_session, key=PROD, base_version=head.version, reason=REASON,
                                            proposer=Proposer.user(world.id), now=NOW).id, actor=world, now=NOW)
    apply_change(db_session, made.id, actor=world, now=NOW)
    assert current_object(db_session, "lahom/born-soft") is not None and _born("applies_to", "lahom/born-soft", PROD) == 0


def test_running_again_makes_no_duplicates(world):
    made = _propose(world, "lahom/born-twice", links=[("out", "applies_to", PROD), ("out", "applies_to", "lahom/born-prod-b")])
    apply_change(db_session, made.id, actor=world, now=NOW)
    before = db_session.execute(select(func.count()).select_from(BrainChange)).scalar()
    again = born_apply.run_born(db_session, made, world, actor_id=world.id, now=NOW, as_import=False, auto=None,
                                host=engine)
    assert again.linked == 0 and again.existed == 2
    assert db_session.execute(select(func.count()).select_from(BrainChange)).scalar() == before
    assert _born("applies_to", "lahom/born-twice", "lahom/born-prod-b") == 1 and _born("applies_to", "lahom/born-twice", PROD) == 1


def test_deleting_the_item_closes_its_born_links(world):
    made = _propose(world, "lahom/born-undo", links=[("out", "applies_to", "lahom/born-prod-b"), ("out", "applies_to", PROD)])
    apply_change(db_session, made.id, actor=world, now=NOW)
    head = current_object(db_session, "lahom/born-undo")
    gone = propose_delete(db_session, key=head.item_key, base_version=head.version, reason=REASON,
                          proposer=Proposer.user(world.id), now=NOW)
    apply_change(db_session, gone.id, actor=world, now=NOW)
    assert current_link(db_session, "applies_to", "lahom/born-undo", "lahom/born-prod-b") is None
    assert current_link(db_session, "applies_to", "lahom/born-undo", PROD) is None


def _auto_create(admin, key, *, links, item_type, **vals):
    with agent_judge():
        made = propose_create(db_session, key=key, brand="COMMON", layer="common", item_type=item_type,
                              values=values(key.split("/")[-1], **vals), reason=REASON, proposer=AGENT,
                              evidence=TWO_SOURCES, links=links, now=NOW, known="")
    apply_change(db_session, made.id, actor=None, now=NOW, auto=AutoLearn(admin.id))
    return made


def test_auto_path_general_broader_is_handed_back_not_carried_and_option_group_goes_in(world):
    create(db_session, world, "lahom/born-wide", item_type="product_line")
    create(db_session, world, GROUP, item_type="option", payload={"pref_label": "문", "category": "문", "option_kind": "group"})
    db_session.commit()
    narrow = _auto_create(world, "lahom/born-narrow", item_type="product_line",
                          links=[("out", "broader", "lahom/born-wide")])
    option = _auto_create(world, "option/doors-single", item_type="option", links=[("out", "broader", GROUP)],
                          payload={"category": "문", "option_kind": "part"})
    assert current_object(db_session, "lahom/born-narrow") is not None
    assert current_link(db_session, "broader", "lahom/born-narrow", "lahom/born-wide") is None
    assert not [e for e in narrow.evidence if e.startswith("link_to:")]  # 숨겨 싣지 않는다
    assert narrow.born_held == [("out", "broader", "lahom/born-wide")]  # 부르는 쪽이 예전 길로 낸다
    assert not db_session.execute(select(BrainChange).where(BrainChange.action == "born_link",
                                                            BrainChange.link_from == "lahom/born-narrow")).first()
    assert current_link(db_session, "broader", "option/doors-single", GROUP) is not None
    assert option.status == "applied" and narrow.status == "applied"


def test_auto_path_allowed_kind_goes_in_directly(world):
    _auto_create(world, "lahom/born-auto-spec", item_type="spec", links=[("out", "applies_to", PROD)])
    assert current_link(db_session, "applies_to", "lahom/born-auto-spec", PROD) is not None


def test_group_broader_shape():
    assert group_broader("broader", "option/doors-single", GROUP)
    assert not group_broader("uses", "option/doors-single", GROUP)
    assert not group_broader("broader", "option/hinges-single", GROUP)  # 분류가 다르다
    assert not group_broader("broader", "option/group-other", GROUP)  # 묶음끼리는 아니다
    assert not group_broader("broader", "lahom/born-narrow", "lahom/born-wide")


def test_mandatory_link_blocks_even_when_target_card_was_rejected(world):
    """꼭 있어야 하는 연결의 대상 카드가 먼저 거절돼도 승인은 막힌다 — 외톨이 제작 조건이 안 생긴다(검토 결함 1)."""
    gone = "lahom/born-must-product2"
    target = _propose(world, gone, item_type="product_line")
    rule = _propose(world, "lahom/born-must-rule2", item_type="build_rule", links=[("out", "applies_to", gone)])
    assert f"link_to:applies_to:{gone}" in rule.evidence
    db_session.commit()
    reject_change(db_session, target.id, actor=world, code=sorted(REJECT_CODES)[0], now=NOW)
    db_session.commit()
    with pytest.raises(BrainTargetError) as caught:
        apply_change(db_session, rule.id, actor=world, now=NOW)
    assert gone in str(caught.value)
    db_session.rollback()
    assert current_object(db_session, "lahom/born-must-rule2") is None
    assert _born("applies_to", "lahom/born-must-rule2", gone) == 0
