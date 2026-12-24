"""brain 인터페이스(:mod:`foms.services.brain.interfaces`) — 정의가 실제 유형만 쓰나 · 위반 · 예외 · 결정 카드 출처 종류."""

from __future__ import annotations

from db import db_session
from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.brain import constants as C
from foms.services.brain.apply import apply_change
from foms.services.brain.bundle_plan import propose_decision
from foms.services.brain.interfaces import INTERFACE_NAMES, INTERFACES, violations
from foms.services.brain.store import current_object
from tests.support.brain_support import NOW, REASON, create, person


def _obj(key: str, item_type: str, *, evidence_kind=None, payload=None, status="active", valid_to=None) -> None:
    db_session.add(BrainObject(
        item_key=key, version=1, brand="COMMON", layer="common", item_type=item_type, name=key, status=status,
        visibility="all", confidence="confirmed", created_by="import", evidence_kind=evidence_kind, payload=payload,
        valid_to=valid_to))


def _link(kind: str, start: str, end: str) -> None:
    db_session.add(BrainLink(kind=kind, from_key=start, to_key=end, version=1, confidence="confirmed", created_by="import"))


def test_definitions_use_only_real_type_names_and_link_kinds():
    assert INTERFACE_NAMES == ("Evidenced", "Valued", "Staged")
    for face in INTERFACES:
        assert face.types and set(face.types) <= set(C.TYPES)
        assert all(r in C.LINK_KINDS or r == "evidence_kind" for r in face.required)
    by_name = {i.name: i for i in INTERFACES}
    assert by_name["Evidenced"].types == C.IDENTITY_TYPES
    assert set(by_name["Staged"].types) == {"policy", "fact", "build_rule", "situation", "template"}
    assert by_name["Staged"].enforced is False and by_name["Valued"].enforced and by_name["Evidenced"].enforced


def test_evidenced_flags_missing_kind_and_exempts_calculator_group(app):
    _obj("t/if-ok", "term", evidence_kind="person")
    _obj("t/if-no", "term")
    _obj("option/group-77", "option", payload={"option_kind": "group"})  # 계산기 묶음 — 예외
    _obj("option/if-plain", "option")  # 묶음 아닌 옵션 — 위반
    _obj("t/if-case", "case")  # 관찰 유형 — 인터페이스 밖
    _obj("t/if-gone", "term", status="retired")  # 사용 중지 — 살아 있는 지식 아님
    db_session.flush()
    got = violations(db_session)["Evidenced"]
    assert {"t/if-no", "option/if-plain"} <= set(got)
    assert not {"t/if-ok", "option/group-77", "t/if-case", "t/if-gone"} & set(got)


def test_a_draft_is_not_counted_as_living_knowledge(app):
    _obj("t/if-draft", "term", status="draft")  # 초안 — 아직 살아 있는 지식이 아니다
    _obj("t/if-live", "term")
    db_session.flush()
    got = violations(db_session)["Evidenced"]
    assert "t/if-live" in got and "t/if-draft" not in got


def test_valued_follows_cardinality_minimums(app):
    _obj("bom/if-none", "bom_rule", evidence_kind="import")  # 최소 1 — 위반
    _obj("bom/if-ok", "bom_rule", evidence_kind="import")
    _link("value_from", "bom/if-ok", "setting:if_key")
    _obj("price/if-calc-none", "price_rule", evidence_kind="import", payload={"basis": "calc"})
    _obj("price/if-calc-ok", "price_rule", evidence_kind="import", payload={"basis": "calc"})
    _link("value_from", "price/if-calc-ok", "calc:product/1")
    _obj("price/if-calc-wrong-end", "price_rule", evidence_kind="import", payload={"basis": "calc"})
    _link("value_from", "price/if-calc-wrong-end", "setting:if_key")  # calc 는 계산기 끝만
    _obj("price/if-derived-one", "price_rule", evidence_kind="import", payload={"basis": "derived"})
    _link("value_from", "price/if-derived-one", "calc:product/1")  # derived 는 둘
    _obj("price/if-brain", "price_rule", evidence_kind="import", payload={"basis": "brain"})  # 최소 0
    _obj("spec/if-free", "spec", evidence_kind="import")  # 최소 0
    db_session.flush()
    got = set(violations(db_session)["Valued"])
    assert got >= {"bom/if-none", "price/if-calc-none", "price/if-calc-wrong-end", "price/if-derived-one"}
    assert not got & {"bom/if-ok", "price/if-calc-ok", "price/if-brain", "spec/if-free"}


def test_staged_lists_items_without_step_and_does_not_force(app):
    _obj("pol/if-stepped", "policy", evidence_kind="import")
    _obj("process/if-step", "process_step", evidence_kind="import")
    _link("at_step", "pol/if-stepped", "process/if-step")
    _obj("pol/if-loose", "policy", evidence_kind="import")
    _obj("term/if-not-staged", "term", evidence_kind="import")  # Staged 유형 아님
    db_session.flush()
    got = violations(db_session)["Staged"]
    assert "pol/if-loose" in got and "pol/if-stepped" not in got and "term/if-not-staged" not in got


def test_decision_card_carries_evidence_kind_decision(app):
    admin = person(db_session, "if_admin")
    create(db_session, admin, "term/if-term", item_type="term", name="합성 낱말")
    card = propose_decision(db_session, key="lahom/owner-if1", name="합성 결정", said="합성 사장님 말씀", decision_no="D902",
                            decided_on="2026-11-01", links=["term/if-term"], reason=REASON, now=NOW)
    assert card.fields["evidence_kind"]["after"] == "decision" and "decision" in C.EVIDENCE_KINDS
    apply_change(db_session, card.id, actor=admin, now=NOW)
    assert current_object(db_session, "lahom/owner-if1").evidence_kind == "decision"
