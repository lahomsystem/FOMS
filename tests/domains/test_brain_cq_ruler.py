"""능력 질문 잣대(설계 글 2026-11-29-brain-cq-ruler 3.1 · 3.2 — 사장님 11-29 승인: 32개 모두 · 맨 위 숫자 '맞게 답함' · 모두 맞아야).

1. 질문표: 요구한 연결 종류마다 그 질문 재료 안에 허용 짝이 있다(61개 모두 — 값 정본은 시작만). 고치기 전 요구는 그대로 남는다.
2. (가): 시작 · 끝 모두 그 질문 재료인 살아 있는 연결만 센다(남의 종류 끝 · 은퇴 · 초안 · 기간 끝난 연결은 안 셈 — 대조군 같이).
3. 상태 넷: 맞게 답함(재료 + 시험 문제 모두 맞음) · 시험 안 봄 · 모자람 · 사람이 정함.
합성 항목만(글 · 금액 · 이름 없음).
"""

from __future__ import annotations

import datetime

import pytest
from sqlalchemy import update

from db import db_session
from foms.persistence.brain.models import BrainLink
from foms.services.brain.apply import apply_change
from foms.services.brain.constants import EXTERNAL_TYPES, TYPES, link_allowed
from foms.services.brain.ontology_cqs import (
    CQS, ERP_NEEDS, HUMAN_BASIS, LINKS_BEFORE_RULER, NEEDS_BEFORE_RULER, RULER_DROPPED, RULER_NEEDS_ADDED,
)
from foms.services.brain.ontology_view import _counts, _coverage, _own_links, ontology_summary
from foms.services.brain.proposals import Proposer, propose_retire
from foms.services.brain.scope import viewer_of
from tests.support.brain_screen_support import TODAY
from tests.support.brain_support import NOW, REASON, create, link, person

BY_ID = {cq.cq_id: cq for cq in CQS}
#: 걸 수는 있지만 뜻이 다른 요구(설계 글 3.2 나 · 라) — 재료로 채울 수 있어도 뺐다.
MEANING_DROPS = {"E03": {"requires"}, "E07": {"requires"}, "P01": {"requires"}, "E06": {"excludes"}}


def _materials(cq) -> set[str]:
    return {need for need in cq.needs if need not in ERP_NEEDS}


def _fillable(materials: set[str], kind: str) -> bool:
    """3.2 규칙 — 그 재료 안에 허용 짝이 하나 이상(값 정본은 끝이 지도 밖이라 시작만)."""
    if kind == "value_from":
        return any(link_allowed(start, kind, end) for start in materials for end in EXTERNAL_TYPES)
    return any(link_allowed(start, kind, end) for start in materials for end in materials)


# ── 1. 질문표 ────────────────────────────────────────────────────────────
def test_every_required_link_is_fillable_from_own_materials():
    assert len(CQS) == 61
    for cq in CQS:
        for kind in cq.links:
            assert _fillable(_materials(cq), kind), (cq.cq_id, kind)


def test_ruler_keeps_old_requirements():
    assert len(LINKS_BEFORE_RULER) == 32 and set(RULER_DROPPED) == set(LINKS_BEFORE_RULER)
    for cq_id, old in LINKS_BEFORE_RULER.items():
        cq, dropped = BY_ID[cq_id], RULER_DROPPED[cq_id]
        assert set(cq.links) <= set(old) and set(cq.links) | dropped == set(old)  # 새로 든 연결은 없다 — 뺀 것만
        before = {n for n in NEEDS_BEFORE_RULER.get(cq_id, cq.needs) if n not in ERP_NEEDS}
        for kind in dropped:  # 뺀 까닭: 고치기 전 재료로 못 걸거나 · 뜻이 다르거나 · 사람이 정함
            assert (not _fillable(before, kind) or kind in MEANING_DROPS.get(cq_id, ())
                    or cq.basis == HUMAN_BASIS), (cq_id, kind)
    assert {i for i, d in RULER_DROPPED.items() if not d} == {"O06", "O10"}  # 재료만 더한 둘
    assert set(RULER_NEEDS_ADDED) == set(NEEDS_BEFORE_RULER) == {"O06", "O10", "S10"}  # 재료를 더한 것은 셋뿐
    for cq_id, old in NEEDS_BEFORE_RULER.items():
        assert BY_ID[cq_id].needs == (*old, *RULER_NEEDS_ADDED[cq_id])
    assert sum(1 for cq in CQS if not cq.links) == 13  # 이을 연결이 없어지는 질문 13(사람 넷 포함)


def test_human_questions_have_no_link_demand():
    human = {cq.cq_id for cq in CQS if cq.basis == HUMAN_BASIS}
    assert human == {"E14", "S14", "D02", "X04"} and all(not BY_ID[i].links for i in human)
    rows = {r["id"]: r for r in _coverage({}, {})["rows"]}
    assert all(rows[i]["human"] and rows[i]["state"] == "human" and rows[i]["links"] == [] for i in human)
    assert not any(r["human"] for i, r in rows.items() if i not in human)


# ── 2. (가) 그 질문 재료끼리 ──────────────────────────────────────────────
@pytest.fixture
def admin(app):
    return person(db_session, "cq_admin")


def _rule(admin, key, **vals):
    """제작 조건(문서 id 없는 회사 지식 — 지식 문서 꼴 검사 밖)."""
    return create(db_session, admin, key, item_type="build_rule", **vals)


def test_own_link_needs_both_ends_in_question_materials(admin):
    create(db_session, admin, "common/cq-door")
    create(db_session, admin, "common/cq-knob", item_type="option")
    _rule(admin, "common/cq-rule")
    link(db_session, admin, "applies_to", "common/cq-rule", "common/cq-door")  # 제작 조건 → 제품 라인
    link(db_session, admin, "applies_to", "common/cq-rule", "common/cq-knob")  # 제작 조건 → 옵션
    viewer = viewer_of(admin)
    own = _own_links(db_session, viewer, TODAY)
    assert own[("build_rule", "applies_to", "product_line")] == 1 and own[("build_rule", "applies_to", "option")] == 1
    rows = {r["id"]: r for r in _coverage(_counts(db_session, viewer, TODAY), own)["rows"]}
    e12 = {l["kind"]: l["count"] for l in rows["E12"]["links"]}  # E12 재료: 제작 조건 · 정책 · 제품 라인 · 상황
    assert e12["applies_to"] == 1  # 옵션 끝은 E12 재료가 아니다 — 안 셈
    o12 = {l["kind"]: l["count"] for l in rows["O12"]["links"]}  # 대조군 O12 재료: 제작 조건 · 옵션 · 가격 규칙 · 상황
    assert o12["applies_to"] == 1  # 제품 라인 끝은 O12 재료가 아니다 — 옵션 끝 하나만
    a02 = rows["A02"]["links"][0]  # 제작 조건이 재료에 없는 질문은 0
    assert a02["kind"] == "at_step" and a02["count"] == 0 and not a02["have"]


def test_value_from_counts_start_only(admin):
    create(db_session, admin, "common/cq-door")
    link(db_session, admin, "value_from", "common/cq-door", "calc:product/7")
    viewer = viewer_of(admin)
    own = _own_links(db_session, viewer, TODAY)
    assert own == {("product_line", "value_from", "ext_calculator"): 1}
    rows = {r["id"]: r for r in _coverage(_counts(db_session, viewer, TODAY), own)["rows"]}
    e01 = {l["kind"]: l["count"] for l in rows["E01"]["links"]}
    assert e01["value_from"] == 1  # 끝(계산기)은 지도 밖 — 시작이 E01 재료(제품 라인)면 셈
    assert {l["kind"]: l["count"] for l in rows["D01"]["links"]}["value_from"] == 0  # 대조군: D01 재료에 제품 라인 없음


def test_retired_and_draft_items_not_counted(admin):
    _rule(admin, "common/cq-live")
    _rule(admin, "common/cq-draft", status="draft")
    _rule(admin, "common/cq-old")
    old = propose_retire(db_session, key="common/cq-old", base_version=1, reason=REASON,
                         proposer=Proposer.user(admin.id), now=NOW)
    apply_change(db_session, old.id, actor=admin, now=NOW)
    counts = _counts(db_session, viewer_of(admin), TODAY)
    assert counts["build_rule"] == 1  # 사용 중만 — 초안 · 은퇴 뺌
    summary = ontology_summary(db_session, viewer_of(admin), today=TODAY)
    row = next(t for g in summary["groups"] for t in g["types"] if t["type"] == "build_rule")
    assert row["count"] == 1


def test_link_to_retired_or_past_valid_to_not_counted(admin):
    for key in ("common/cq-a", "common/cq-b", "common/cq-c", "common/cq-d"):
        create(db_session, admin, key, item_type="option")
    link(db_session, admin, "broader", "common/cq-a", "common/cq-b")  # 끝이 은퇴할 연결
    link(db_session, admin, "broader", "common/cq-c", "common/cq-d")  # 기간이 끝날 연결
    viewer = viewer_of(admin)
    assert _own_links(db_session, viewer, TODAY)[("option", "broader", "option")] == 2  # 대조군: 둘 다 살아 있을 때
    retire = propose_retire(db_session, key="common/cq-b", base_version=1, reason=REASON,
                            proposer=Proposer.user(admin.id), now=NOW)
    apply_change(db_session, retire.id, actor=admin, now=NOW)
    db_session.execute(update(BrainLink).where(BrainLink.from_key == "common/cq-c", BrainLink.superseded_at.is_(None))
                       .values(valid_to=TODAY - datetime.timedelta(days=1)))
    assert _own_links(db_session, viewer, TODAY).get(("option", "broader", "option"), 0) == 0
    link(db_session, admin, "broader", "common/cq-a", "common/cq-d")  # 살아 있는 같은 종류 연결은 센다
    assert _own_links(db_session, viewer, TODAY)[("option", "broader", "option")] == 1


def test_three_links_anywhere_no_longer_full_score():
    """옛 구멍 — 종류마다 아무 데나 연결 하나면 모든 질문이 '있음'이었다. 이제 그 질문 재료끼리가 아니면 안 센다."""
    counts = {t: 1 for t in TYPES}
    anywhere = {("drawing_rule", "applies_to", "product_line"): 1, ("template", "at_step", "process_step"): 1,
                ("bom_rule", "value_from", "ext_setting"): 1, ("tone", "broader", "tone"): 1,
                ("option", "requires", "spec"): 1, ("option", "excludes", "spec"): 1,
                ("lesson", "decided_by", "owner_decision"): 1}
    cq = _coverage(counts, anywhere, frozenset(ERP_NEEDS))
    assert cq["covered"] == sum(1 for c in CQS if not c.links) == 13 < 61
    assert all(r["covered"] == (not r["links"]) for r in cq["rows"])


# ── 3. 상태 넷 ──────────────────────────────────────────────────────────
def _full(cq):
    """그 질문의 재료 · 연결을 모두 채운 (수, 연결)."""
    start = next(iter(sorted(_materials(cq))))
    return {t: 1 for t in TYPES}, {(start, k, "ext_calculator" if k == "value_from" else start): 1 for k in cq.links}


def test_state_answered_needs_all_exam_items_right():
    counts, own = _full(BY_ID["E01"])
    rows = lambda exam: {r["id"]: r for r in _coverage(counts, own, exam={"by_cq": exam})["rows"]}  # noqa: E731
    assert rows({"E01": {"right": 2, "judged": 2}})["E01"]["state"] == "answered"
    assert rows({"E01": {"right": 1, "judged": 2}})["E01"]["state"] == "short"  # 하나라도 틀리면 모자람(9절 질문 3)
    assert rows({"E01": {"right": 0, "judged": 0}})["E01"]["state"] == "untested"  # 판정받은 문제 0 — 시험 안 봄
    got = _coverage(counts, own, exam={"by_cq": {"E01": {"right": 2, "judged": 2}}, "run_at": "2026-11-25",
                                       "tagged": 3, "untagged": 4})
    assert got["answered"] == 1 and got["exam_info"] == {"run_at": "2026-11-25", "tagged": 3, "untagged": 4}
    assert got["rows"][0]["exam"] == {"right": 2, "judged": 2}
    assert _coverage(counts, own)["exam_info"] is None  # 시험 값이 없으면 판정 없음


def test_state_untested_short_human():
    counts, own = _full(BY_ID["E01"])
    rows = {r["id"]: r for r in _coverage(counts, own, exam={"by_cq": {"E14": {"right": 0, "judged": 2},
                                                                       "E02": {"right": 2, "judged": 2}}})["rows"]}
    assert rows["E01"]["state"] == "untested" and rows["E01"]["covered"]  # 재료 이어짐 + 판정 없음
    assert rows["E02"]["state"] == "short" and not rows["E02"]["covered"]  # 재료가 모자라면 시험을 다 맞아도 모자람
    assert rows["E14"]["state"] == "human"  # 사람이 정함은 시험과 상관없이
    got = _coverage(counts, own)
    assert got["answered"] + got["untested"] + got["short"] + got["human"] == 61 and got["human"] == 4


def test_erp_needs_and_covered_before_keep_meaning(admin):
    viewer = viewer_of(admin)
    off = ontology_summary(db_session, viewer, today=TODAY)["cq"]
    on = ontology_summary(db_session, viewer, today=TODAY, erp=True)["cq"]
    assert "covered_before" not in off and on["covered_before"] == off["covered"]  # 켜기 전 (가) 수 — 같은 모집단
    p09_off, p09_on = (next(r for r in cq["rows"] if r["id"] == "P09") for cq in (off, on))
    assert not p09_off["covered"] and p09_off["state"] == "short"  # 주문만 드는 질문 — 꺼짐이면 못 푼다
    assert p09_on["covered"] and p09_on["state"] == "untested"  # 켜면 재료 이어짐 · 시험 번호가 없어 시험 안 봄
    x01_off, x01_on = (next(r for r in cq["rows"] if r["id"] == "X01") for cq in (off, on))
    assert x01_off == x01_on  # 대조군: ERP 재료가 없는 질문은 그대로
    assert on["answered"] == off["answered"] == 0  # 맨 위 숫자는 시험까지 지난 수 — ERP 를 켜도 0 에서 시작
