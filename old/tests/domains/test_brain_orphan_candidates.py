"""외톨이 지식 후보 뽑기(읽기 전용) — 외톨이 판정 · 허용 종류 판정 · 글자 맞춤 · 벡터 이웃. 합성 항목만."""

from __future__ import annotations

import datetime

from db import db_session
from foms.persistence.brain.models import BrainLink, BrainObject
from foms.persistence.brain.vectors import brain_embeddings, vector_metadata
from foms.services.brain.orphan_candidates import allowed_kinds, candidates, load_context, orphans, report


def obj(key, item_type, name, text="", *, status="active", payload=None, superseded=False, brand="LAHOM",
        visibility="all", valid_to=None):
    db_session.add(BrainObject(item_key=key, version=1, brand=brand, layer="common", item_type=item_type, name=name,
                               text=text, status=status, visibility=visibility, payload=payload or {}, valid_to=valid_to,
                               confidence="confirmed",
                               created_by="import",
                               superseded_at=datetime.datetime(2026, 11, 1) if superseded else None))


def link(kind, a, b, *, superseded=False, valid_to=None):
    db_session.add(BrainLink(kind=kind, from_key=a, to_key=b, version=1, confidence="confirmed", created_by="import",
                             valid_to=valid_to, superseded_at=datetime.datetime(2026, 11, 1) if superseded else None))


def test_orphan_rule_active_current_and_valid_links(app):
    obj("a.linked", "fact", "연결된 사실")
    obj("b.linked", "product_line", "연결된 제품")
    obj("c.lonely", "fact", "혼자인 사실")
    obj("d.retired", "fact", "은퇴한 것", status="retired")
    obj("e.old", "fact", "옛 판", superseded=True)
    obj("f.closedlink", "fact", "끊긴 연결만")
    obj("g.expired", "fact", "기간 끝난 연결만")
    link("applies_to", "a.linked", "b.linked")
    link("uses", "f.closedlink", "x.none", superseded=True)
    link("uses", "g.expired", "x.none", valid_to=datetime.date(2026, 1, 1))
    db_session.commit()
    assert orphans(db_session) == ["c.lonely", "f.closedlink", "g.expired"]


def test_orphan_rule_matches_the_night_job_on_period_and_link_end(app):
    today = datetime.date(2026, 12, 10)
    obj("a.ended", "fact", "기간 끝난 사실", valid_to=datetime.date(2026, 12, 1))
    obj("b.live", "fact", "기간 안 사실", valid_to=today)
    obj("c.far", "fact", "먼 끝 연결만", )
    obj("d.pl", "product_line", "연결 상대")
    link("applies_to", "c.far", "d.pl", valid_to=datetime.date(2026, 12, 1))  # 끝난 연결 — 연결 없음과 같다
    db_session.commit()
    ctx = load_context(db_session, today)
    assert orphans(db_session, ctx) == ["b.live", "c.far", "d.pl"]


def test_candidates_stay_in_own_brand_or_common_and_skip_admin_cards(app):
    obj("me.fact", "fact", "나의 사실", "라인가 라인나 라인다 라인라 말이 나온다")
    obj("same.line", "product_line", "라인가")
    obj("common.line", "product_line", "라인나", brand="COMMON")
    obj("other.line", "product_line", "라인다", brand="OTHER")
    obj("admin.line", "product_line", "라인라", visibility="admin")
    db_session.commit()
    assert {c["key"] for c in candidates(db_session, "me.fact")} == {"same.line", "common.line"}


def test_allowed_kinds_direction_and_none(app):
    pairs = {(m["kind"], m["direction"]) for m in allowed_kinds("fact", "product_line")}
    assert ("applies_to", "out") in pairs and ("applies_to", "in") not in pairs
    assert ("broader", "out") not in {(m["kind"], m["direction"]) for m in allowed_kinds("fact", "policy")}
    assert ("broader", "out") in {(m["kind"], m["direction"]) for m in allowed_kinds("fact", "fact")}
    assert allowed_kinds("tone", "brand") == []  # 허용 없음 짝


def test_text_match_by_name_and_alias_with_allowed_marks(app):
    obj("lonely.fact", "fact", "사실 하나", "ㄱ자 문은 여닫이 제작이 필요하고 별칭말도 있다")
    obj("line.l", "product_line", "ㄱ자 문")
    obj("term.alias", "term", "다른이름", payload={"aliases": ["별칭말"]})
    obj("brand.b", "brand", "브랜드 이름", "")
    obj("short.x", "term", "ㄱ")  # 한 글자 이름은 맞추지 않는다
    obj("lonely.brand", "brand", "겹침 브랜드", "사실 하나 라는 말이 글에 있다")
    link("uses", "line.l", "term.alias")
    db_session.commit()
    ctx = load_context(db_session)
    got = {c["key"]: c for c in candidates(db_session, "lonely.fact", ctx)}
    assert set(got) == {"line.l", "term.alias"} and got["line.l"]["matched"] == ["ㄱ자 문"]
    assert got["line.l"]["via"] == ["text"] and not got["line.l"]["no_allowed"]
    assert {(m["kind"], m["direction"]) for m in got["line.l"]["allowed"]} >= {("applies_to", "out")}
    assert got["term.alias"]["matched"] == ["별칭말"] and ("uses", "out") in {
        (m["kind"], m["direction"]) for m in got["term.alias"]["allowed"]}
    brand = candidates(db_session, "lonely.brand", ctx)
    assert [c["key"] for c in brand] == ["lonely.fact"] and brand[0]["no_allowed"] is True
    assert candidates(db_session, "nope", ctx) == []


def test_embedding_neighbours_and_report_numbers(app):
    engine = db_session.get_bind()
    vector_metadata.create_all(engine)
    try:
        _embedding_body()
    finally:
        db_session.remove()
        vector_metadata.drop_all(engine)


def _embedding_body():
    obj("o.one", "fact", "하나")
    obj("o.two", "fact", "둘")
    obj("o.three", "fact", "셋")
    obj("o.far", "fact", "먼 것")
    link("uses", "o.far", "o.nowhere")
    for key, vec in (("o.one", [1.0, 0.0]), ("o.two", [0.9, 0.1]), ("o.three", [0.0, 1.0]), ("o.far", [-1.0, 0.0])):
        db_session.execute(brain_embeddings.insert().values(source_kind="brain_item", source_key=key, model="m",
                                                            dimension=2, embedding=vec, text_hash="h"))
    db_session.commit()
    ctx = load_context(db_session)
    near = candidates(db_session, "o.one", ctx)
    assert [c["key"] for c in near] == ["o.two", "o.three", "o.far"] and near[0]["via"] == ["embedding"]
    assert near[0]["similarity"] > 0.99 and near[0]["other_linked"] is False and near[2]["other_linked"] is True
    summary = report(db_session)["summary"]
    assert summary["orphans"] == 3 and summary["with_candidates"] == 3 and summary["only_no_allowed"] == 0
