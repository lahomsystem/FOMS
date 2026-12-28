"""온톨로지 탭 자료(설계서 2026-11-12 온톨로지 7절 · D187 · D188) — Palantir Ontology Manager 꼴, 읽기만.

왼쪽 목록(종류 · 연결 · 동작 · 능력 질문 점수)과 오른쪽 상세(속성 틀 · 채움 · 연결 · 예시)가 **보는 사람의 보기 범위로**
세는지(같은 모집단의 음성 대조군 — ADMIN 에게는 보이는 가격 재량 · 관리 항목이 CS 팀장에게는 0), 표준 이름이 모든 종류 ·
연결에 있는지, 능력 질문 점수가 물건이 생기면 오르는지. 합성 항목만.
"""

from __future__ import annotations

import pytest

from db import db_session
from foms.services.brain.constants import LINK_KINDS, TYPES
from foms.services.brain.ontology_cqs import CQS
from foms.services.brain.ontology_view import (
    LINK_STANDARDS, TYPE_STANDARDS, _coverage, ontology_summary, ontology_type,
)
from foms.services.brain.schemas import TYPE_SCHEMAS
from foms.services.brain.scope import viewer_of
from tests.support.brain_screen_support import TODAY, world


@pytest.fixture
def who(app):
    people = world(db_session)
    return {"users": people, **{name: viewer_of(user) for name, user in people.items()}}


def _types(summary):
    return {t["type"]: t["count"] for g in summary["groups"] for t in g["types"]}


def test_summary_counts_within_scope_and_names_every_type_and_link(who):
    admin, cs = ontology_summary(db_session, who["admin"], today=TODAY), ontology_summary(db_session, who["cs_mgr"], today=TODAY)
    assert set(_types(admin)) == set(TYPES)  # 바깥 정본 · 사본은 물건 종류가 아니다
    assert _types(admin)["price_rule"] == 1 and _types(cs)["price_rule"] == 0  # 가격 재량은 범위 밖 — 대조군
    assert _types(admin)["question"] == 1 and _types(cs)["question"] == 0
    links = {l["kind"]: l["count"] for l in admin["links"]}
    assert [l["kind"] for l in admin["links"]] == list(LINK_KINDS)
    assert links["applies_to"] == 3 and {l["kind"]: l["count"] for l in cs["links"]}["applies_to"] == 1
    assert links["value_from"] == 2 and admin["actions"] and any(a["agent"] for a in admin["actions"])
    assert set(TYPE_STANDARDS) == set(TYPES) and set(LINK_STANDARDS) == set(LINK_KINDS)
    assert admin["group_labels"]["external"]  # 바깥 묶음 이름도 실음(연결 끝 줄임 글)


def test_detail_lists_schema_props_with_fill_and_links_with_counts(who):
    detail = ontology_type(db_session, who["admin"], "product_line", today=TODAY)
    paths = [p["path"] for p in detail["props"]]
    assert paths == [p.path for p in TYPE_SCHEMAS["product_line"]]
    text = next(p for p in detail["props"] if p["path"] == "text")
    assert (text["filled"], text["total"], text["required"], text["standard"]) == (2, 2, "always", "skos:definition")
    door = next(p for p in detail["props"] if p["path"] == "payload.door_kinds")
    assert door["filled"] == 0 and {c["label"] for c in door["choices"]} >= {"여닫이", "슬라이딩"}
    out = {(l["direction"], l["kind"]): l for l in detail["links"]}
    assert out[("out", "value_from")]["count"] == 2 and out[("out", "value_from")]["external"]
    assert out[("in", "applies_to")]["count"] == 3  # 들어오는 수는 시작 항목을 볼 수 있는 것만
    cs = ontology_type(db_session, who["cs_mgr"], "product_line", today=TODAY)
    assert {(l["direction"], l["kind"]): l for l in cs["links"]}[("in", "applies_to")]["count"] == 1
    assert {e["key"] for e in detail["examples"]} == {"common/door", "common/slide"}
    assert ontology_type(db_session, who["admin"], "no_such_type", today=TODAY) is None
    step = ontology_type(db_session, who["admin"], "process_step", today=TODAY)
    assert {"payload.days_to_next", "payload.weekdays"} <= {p["path"] for p in step["props"]}


def test_competency_question_score_rises_when_needed_kinds_exist(who):
    before = ontology_summary(db_session, who["admin"], today=TODAY)["cq"]
    assert before["total"] == len(CQS) == 61
    erp = next(r for r in before["rows"] if any(n["erp"] for n in r["needs"]))
    assert not erp["covered"]  # ERP 주문 물건은 아직 없다(설계서 5.5 승인 대기)
    target = next(cq for cq in CQS if cq.links and not any(n.startswith("erp:") for n in cq.needs))
    counts = {n: 1 for n in target.needs}
    start = next(n for n in target.needs)  # 그 질문 재료끼리 이은 연결(시작 · 끝 모두 재료 — 값 정본은 바깥 자리 끝)
    own = {(start, k, "ext_calculator" if k == "value_from" else start): 1 for k in target.links}
    got = {r["id"]: r for r in _coverage(counts, own)["rows"]}
    assert got[target.cq_id]["covered"] is True  # 필요한 종류 · 그 재료끼리 연결이 다 있으면 (가) 됨
    assert got_row(counts, {}, target.cq_id)["covered"] is False  # 연결 하나라도 없으면 '모자람' — 대조군
    assert sum(r["covered"] for r in before["rows"]) == before["covered"]


def got_row(counts, own, cq_id):
    return next(r for r in _coverage(counts, own)["rows"] if r["id"] == cq_id)


def _before_ruler() -> dict:
    """잣대 고침(설계 글 2026-11-29-brain-cq-ruler 3.2) 전 표 — 질문 번호 → (재료, 연결). D204 · D250 시험은 이 표와 견준다."""
    from foms.services.brain.ontology_cqs import LINKS_BEFORE_RULER, NEEDS_BEFORE_RULER

    return {cq.cq_id: (NEEDS_BEFORE_RULER.get(cq.cq_id, cq.needs), LINKS_BEFORE_RULER.get(cq.cq_id, cq.links))
            for cq in CQS}


def test_d204_question_table_drops_only_the_two_unfillable_links_and_keeps_the_old_demands():
    """D204 — 상담 질문 뜻으로는 채울 길이 없는 ``part_of`` · ``uses`` 만 뺐고, 빈 자리는 ``applies_to`` 로만 채웠다. 옛 요구는 그대로 남는다.
    (잣대 고침 전 표 :func:`_before_ruler` 와 견준다 — 그 뒤 고침은 test_brain_cq_ruler.py 가 본다.)"""
    from foms.services.brain.ontology_cqs import D204_DROPPED, D250_DROPPED, LINKS_BEFORE_D204

    now = {cq_id: set(links) for cq_id, (_needs, links) in _before_ruler().items()}
    assert not any(D204_DROPPED & links for links in now.values())  # 지금 표에는 두 연결이 없다
    assert set(LINKS_BEFORE_D204) == {i for i, old in LINKS_BEFORE_D204.items() if D204_DROPPED & set(old)}
    for cq_id, old in LINKS_BEFORE_D204.items():
        assert set(old) - D204_DROPPED - D250_DROPPED.get(cq_id, frozenset()) <= now[cq_id]  # 남은 요구는 그대로(D250 몫 빼고)
        assert now[cq_id] - set(old) <= {"applies_to"}  # 새로 든 것은 '구성 → 적용'뿐
    untouched = [cq_id for cq_id in now if cq_id not in LINKS_BEFORE_D204]
    assert len(untouched) == 61 - len(LINKS_BEFORE_D204) and all(not (D204_DROPPED & now[i]) for i in untouched)


def test_d250_question_table_drops_only_links_the_question_materials_cannot_carry():
    """D250 — 재료가 정책 · 공정 단계 · 상황 · ERP 물건인 질문에서 ``requires`` 를, 할인 질문에서 ``excludes`` 를 뺐다(그 재료로는 걸 수
    없는 연결). 빈 자리는 그 재료에 걸 수 있는 연결로만 채웠고(E09 ``decided_by``), 옛 요구는 그대로 남는다."""
    from foms.services.brain.constants import ALLOWED_LINKS
    from foms.services.brain.ontology_cqs import D250_DROPPED, LINKS_BEFORE_D250

    table = _before_ruler()  # 잣대 고침 전 표와 견준다(옛 요구 기록은 그대로)
    assert set(LINKS_BEFORE_D250) == set(D250_DROPPED) and len(D250_DROPPED) == 9
    for cq_id, old in LINKS_BEFORE_D250.items():
        (needs, links), dropped = table[cq_id], D250_DROPPED[cq_id]
        assert dropped <= set(old) and not dropped & set(links)  # 뺀 것은 옛 요구에 있었고 그 뒤 표에는 없다
        assert set(old) - dropped <= set(links)  # 나머지 요구는 그대로
        assert set(links) - set(old) <= {"decided_by"}  # 새로 든 것은 사장님 결정 잇기뿐
        materials = {need for need in needs if not need.startswith("erp:")}
        for kind in dropped:  # 뺀 연결은 그 질문의 재료에서 시작할 수 없다
            assert not materials & ALLOWED_LINKS[kind][0]
        for kind in links:  # 남은 · 새 연결은 그 질문의 재료에서 시작할 수 있다
            assert materials & ALLOWED_LINKS[kind][0], (cq_id, kind)
    assert [i for i, (_n, links) in table.items() if "decided_by" in links] == ["E09"]
