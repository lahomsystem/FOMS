"""이어진 지식 보이기(설계서 2026-12-07 2.1) — 끄면 예전 그대로(같은 바이트) · 켜면 항목 줄 아래 한 줄과 머리말 안내 ·
회사 지식 표에서 허용 종류만 양쪽에 · 항목당 6개.

합성 항목만(네트워크 0). 손님 글 · 개인정보 없음.
"""

from __future__ import annotations

import datetime

from db import db_session
from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.cs_agent import brain_prompt as bp
from foms.services.cs_agent.knowledge_doc import ApprovedKnowledge, KnowledgeItem
from foms.services.cs_agent.onto_settings import OntoFlags, onto_flags
from foms.services.cs_agent.ontology import Ontology, OntoItem, load_ontology
from foms.services.cs_agent.ontology_text import LINKS_NOTE, OLD_HEAD, ONTO_HEAD

TODAY = datetime.date(2026, 12, 7)
LINKS = {"urgent-install": ("install-date-confirm",), "install-date-confirm": ("urgent-install",)}


def knowledge(onto=None):
    items = (KnowledgeItem(item_id="urgent-install", kind="fact", intents=(), text="긴급 시공 안내", status="approved"),
             KnowledgeItem(item_id="install-date-confirm", kind="policy", intents=(), text="시공일 확인", status="approved"))
    return ApprovedKnowledge("LAHOM", 3, items, None, onto)


def test_switched_off_is_byte_for_byte_the_same():
    old = bp.knowledge_text(knowledge())
    assert bp.knowledge_text(knowledge(Ontology(OntoFlags(labels=True)))) == bp.knowledge_text(
        knowledge(Ontology(OntoFlags(labels=True, links=False))))
    assert bp.knowledge_text(knowledge(Ontology(OntoFlags(), links={}))) == old
    assert "이어진 지식" not in old and OLD_HEAD in old
    assert onto_flags({"onto_links_line_enabled": True}).links is True and OntoFlags(links=True).any is False


def test_links_line_and_head_note_when_switched_on():
    onto = Ontology(OntoFlags(labels=True, links=True), links=LINKS,
                    extra=(OntoItem("lahom/colors-term", "용어", "색", "색 말", ()),))
    lines = bp.knowledge_text(knowledge(onto)).splitlines()
    assert lines[0] == OLD_HEAD + LINKS_NOTE
    assert lines[1].startswith("[urgent-install]") and lines[2].strip() == "이어진 지식: [install-date-confirm]"
    assert lines[3].startswith("[install-date-confirm]") and lines[4].strip() == "이어진 지식: [urgent-install]"
    withextra = Ontology(OntoFlags(labels=True, prompt=True, links=True), links={"onto:lahom/colors-term": ("a", "b")},
                         extra=onto.extra)
    text = bp.knowledge_text(knowledge(withextra)).splitlines()
    assert text[0] == ONTO_HEAD + LINKS_NOTE
    i = next(n for n, ln in enumerate(text) if ln.startswith("[onto:lahom/colors-term]"))
    assert text[i + 1].strip() == "이어진 지식: [a] · [b]"


def obj(key, item_type, text, *, doc_id=None, status="active"):
    db_session.add(BrainObject(item_key=key, version=1, brand="LAHOM", layer="common", item_type=item_type, name=key,
                               text=text, status=status, visibility="all", payload={"doc_id": doc_id} if doc_id else {},
                               confidence="confirmed", created_by="import"))


def link(kind, a, b, *, superseded=False):
    db_session.add(BrainLink(kind=kind, from_key=a, to_key=b, version=1, confidence="confirmed", created_by="import",
                             superseded_at=datetime.datetime(2026, 11, 1) if superseded else None))


def test_load_reads_allowed_kinds_both_sides_capped_and_without_internal(app):
    obj("fact.urgent", "fact", "긴급", doc_id="urgent-install")
    obj("policy.date", "policy", "확인", doc_id="install-date-confirm")
    obj("term.color", "term", "색 말")
    obj("term.secret", "term", "[내부] 비공개 말")
    for n in range(8):
        obj(f"term.t{n}", "term", f"말 {n}")
    link("refines", "fact.urgent", "policy.date")
    link("uses", "fact.urgent", "term.color")
    link("applies_to", "fact.urgent", "term.t0")  # 허용 종류 아님
    link("requires", "fact.urgent", "term.secret")  # [내부] 항목 — 빠진다
    link("uses", "fact.urgent", "none.missing")  # 한쪽이 안 보임
    link("uses", "fact.urgent", "term.t1", superseded=True)  # 옛 판
    link("uses", "fact.urgent", "fact.urgent")  # 자기 자신
    for n in range(2, 8):
        link("uses", "policy.date", f"term.t{n}")
    db_session.commit()
    onto = load_ontology(db_session, "LAHOM", OntoFlags(labels=True, links=True), today=TODAY)
    assert onto.links["urgent-install"] == ("install-date-confirm", "onto:term.color")
    assert onto.links["onto:term.color"] == ("urgent-install",)
    assert onto.links["install-date-confirm"] == ("onto:term.t2", "onto:term.t3", "onto:term.t4", "onto:term.t5",
                                                   "onto:term.t6", "onto:term.t7")
    assert len(onto.links["install-date-confirm"]) == 6 and "onto:term.t0" not in onto.links
    assert not any("secret" in i for v in onto.links.values() for i in v)
    assert load_ontology(db_session, "LAHOM", OntoFlags(labels=True), today=TODAY).links == {}  # 칸 끔
