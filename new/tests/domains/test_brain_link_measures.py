"""재는 자(설계서 2026-11-26 온톨로지 잇기 3.1 · 8절) — 읽기만 하는 잇기 수 · 실제 쓰임 순 정렬.

- 잇기 없는 살아 있는 지식 수 · 비율: 반영 상태만(초안은 뺌), 볼 수 없는 끝으로 가는 잇기는 세지 않는다(도면팀만 보는 규칙의
  잇기는 CS 팀장에게 '잇기 없음' — 같은 모집단의 대조군).
- 글이 다른 지식 이름(이름 · 다른 이름)을 말하는데 안 이어진 짝: 이을 수 있음 / 틀이 막음, 이미 이어진 짝 · 3자 미만 이름은 뺀다.
- 새 지식이 생긴 날 이어진 비율(최근 30일): 다음 날 이어진 것 · 창 밖 옛 지식은 세지 않는다.
- 다시 볼 연결 수(연결 수명 설계 글 2026-11-29 단계 1): 이을 때 판과 지금 판의 이름 · 글을 견준다 — 끝(제품) 글만 바뀐 '적용'은
  세지 않고(Q2) 시작 글이 바뀐 사람 연결은 센다, 다시 확인 칸 수와 같다 · 은퇴 지식에서 나가는 연결 수(연결 없는 은퇴는 대조군).
- 온톨로지 능력 질문 응답의 ``linked_pct`` · 품질 수 API 의 ``linking`` 칸.
- 쓰인 횟수 정렬: 판 줄 칸(아무도 올리지 않음)이 아니라 따로 센 합으로 — 세기 전 순서가 대조군.

합성 항목만(이름 · 글은 지어낸 것).
"""

from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain.apply import apply_change
from foms.services.brain.ontology_view import _coverage, ontology_summary, ontology_type
from foms.services.brain.link_life import recheck_links_view
from foms.services.brain.proposals import Proposer, propose_retire, propose_update
from foms.services.brain.quality import MIN_MENTION, link_measures, linked_share, mention_pairs, quality_counts
from foms.services.brain.scope import viewer_of
from foms.services.brain.usage import READER_CS, count_reads
from foms.services.cs_agent.onto_find import RULE_TYPES, _rules
from foms.services.cs_agent.onto_follow import _linked
from models import User
from tests.support.brain_support import NOW, REASON, create, link, person

TODAY = datetime.date(2026, 11, 3)  # NOW(11-02 한국 10시) 다음 날
NEXT_DAY = NOW + datetime.timedelta(days=1)


@pytest.fixture
def who(app):
    admin = person(db_session, "lm_admin")
    cs_mgr = person(db_session, "lm_cs_mgr", role="MANAGER", team="CS")
    create(db_session, admin, "common/m-door", name="합성 큰 문짝", text="합성 설명 하나")
    create(db_session, admin, "common/m-slide", name="합성 미닫이", text="합성 설명 둘", payload={"aliases": ["합성 옆문"]})
    create(db_session, admin, "common/m-short", name="짝짝", text="합성 설명 셋")
    create(db_session, admin, "common/m-rule-a", item_type="build_rule", name="합성 규칙 가", text="합성큰 문짝은 여닫이만")
    create(db_session, admin, "common/m-rule-b", item_type="build_rule", name="합성 규칙 나", text="합성 미닫이는 짝짝 둘")
    create(db_session, admin, "common/m-rule-c", item_type="build_rule", name="합성 규칙 다", text="합성 옆문 쪽")
    create(db_session, admin, "common/m-word", item_type="term", name="합성 낱말", text="합성 큰 문짝을 부르는 말")
    create(db_session, admin, "common/m-draw", item_type="drawing_rule", layer="drawing", name="합성 도면 규칙",
           text="합성 설명 넷", visibility="team:DRAWING")
    create(db_session, admin, "common/m-late", name="합성 늦은 것", text="합성 설명 다섯")
    create(db_session, admin, "common/m-late-rule", item_type="build_rule", name="합성 규칙 라", text="합성 설명 여섯")
    create(db_session, admin, "common/m-old", name="합성 옛 것", text="합성 설명 일곱", now=NOW - datetime.timedelta(days=40))
    create(db_session, admin, "common/m-draft", item_type="build_rule", name="합성 초안", text="합성 큰 문짝", status="draft")
    link(db_session, admin, "applies_to", "common/m-rule-a", "common/m-door")
    link(db_session, admin, "applies_to", "common/m-draw", "common/m-slide")
    link(db_session, admin, "applies_to", "common/m-late-rule", "common/m-short", now=NEXT_DAY)
    later = NOW + datetime.timedelta(hours=2)
    for key, text in (("common/m-door", "합성 설명 고침"), ("common/m-rule-b", "합성 미닫이는 짝짝 셋")):
        # 잇기 뒤 고친 항목 · 잇기 없는 항목 고침(대조군)
        fix = propose_update(db_session, key=key, base_version=1, after={"text": text}, reason=REASON,
                             proposer=Proposer.user(admin.id), now=later, known="")
        apply_change(db_session, fix.id, actor=admin, now=later)
    db_session.commit()
    return {"admin": viewer_of(admin), "cs_mgr": viewer_of(cs_mgr)}


def test_unlinked_counts_only_active_items_and_links_whose_ends_the_viewer_sees(who):
    admin = link_measures(db_session, who["admin"], today=TODAY)
    assert (admin["alive"], admin["unlinked"], admin["unlinked_pct"]) == (11, 5, 45)  # 초안은 살아 있는 지식이 아니다
    cs = link_measures(db_session, who["cs_mgr"], today=TODAY)
    assert (cs["alive"], cs["unlinked"], cs["unlinked_pct"]) == (10, 6, 60)  # 미닫이의 잇기는 도면팀 규칙에서 온다
    assert linked_share(db_session, who["admin"], today=TODAY) == {"alive": 11, "linked": 6, "pct": 55}
    assert linked_share(db_session, who["cs_mgr"], today=TODAY) == {"alive": 10, "linked": 4, "pct": 40}


def test_name_mentions_without_a_link_split_into_open_and_blocked(who):
    # 규칙 나 → 미닫이(이름) · 규칙 다 → 미닫이(다른 이름)는 이을 수 있음, 낱말 → 큰 문짝은 틀이 막음.
    # 규칙 가 → 큰 문짝은 이미 이어짐, '짝짝'은 3자 미만, 초안이 말한 이름은 세지 않는다.
    assert link_measures(db_session, who["admin"], today=TODAY)["mention_pairs"] == {"open": 2, "blocked": 1}


def test_mention_pairs_ignore_spacing_self_names_and_short_names():
    def row(key, item_type, name, text, payload=None):
        return type("Row", (), {"item_key": key, "item_type": item_type, "name": name, "text": text, "payload": payload})

    rows = [row("a", "product_line", "합성 붙박이장", "합성 붙박이장 설명"), row("b", "build_rule", "합성 규칙", "합성붙박이 장은 짝"),
            row("c", "term", "짝", "합성 규칙 쓰는 곳"), row("d", "build_rule", "합성 다른 규칙", "합성 붙박이장 · 합성 붙박이장")]
    assert MIN_MENTION == 3
    got = mention_pairs(rows, tied={frozenset(("a", "d"))})
    assert got == {"open": 1, "blocked": 1}  # b→a 이을 수 있음 · c→b(낱말 → 제작 조건) 틀이 막음 · '짝'은 짧음 · a↔d 이어짐


def test_same_day_link_rate_in_the_last_30_days(who):
    admin = link_measures(db_session, who["admin"], today=TODAY)["same_day"]
    assert admin == {"days": 30, "new": 10, "linked": 4, "pct": 40}  # 옛 것(40일 전)은 창 밖 · 다음 날 이은 둘은 안 셈
    cs = link_measures(db_session, who["cs_mgr"], today=TODAY)["same_day"]
    assert cs == {"days": 30, "new": 9, "linked": 2, "pct": 22}


def test_same_day_rate_is_split_by_who_made_the_item_and_old_keys_stay(who):
    # 12-11 설계서 4절 — 어느 길이 새는지 보이게 만든 이별로 나눈다. 기존 same_day 칸은 그대로(위 시험이 지킨다)
    measures = link_measures(db_session, who["admin"], today=TODAY)
    assert measures["same_day_by_maker"] == {"user": {"new": 10, "linked": 4, "pct": 40}}  # 합이 same_day 와 같다
    slide = db_session.query(BrainObject).filter_by(item_key="common/m-slide", version=1).one()
    slide.created_by = "agent:cs_handoff_learning"  # 처음 판을 에이전트가 만든 것으로
    db_session.commit()
    split = link_measures(db_session, who["admin"], today=TODAY)
    assert split["same_day_by_maker"] == {"agent:cs_handoff_learning": {"new": 1, "linked": 1, "pct": 100},
                                          "user": {"new": 9, "linked": 3, "pct": 33}}
    assert split["same_day"] == measures["same_day"] and set(split["same_day"]) == {"days", "new", "linked", "pct"}
    cs = link_measures(db_session, who["cs_mgr"], today=TODAY)["same_day_by_maker"]
    assert sum(row["new"] for row in cs.values()) == 9  # 보는 사람 범위를 따른다


def test_same_day_split_separates_old_batch_steady_auto_and_steady_human(app):
    admin = person(db_session, "lm_split_admin")
    day = datetime.datetime(2026, 12, 1, 1, 0)  # 한국 10시

    def make(key, now, **extra):
        return create(db_session, admin, key, now=now, **extra)

    make("common/s-old", datetime.datetime(2026, 11, 20, 1, 0))  # 잇는 장치(11-27) 앞 — 이어지지 않음
    for i in range(20):  # 30초 간격 20개 = 10분 안 한 무리
        make(f"common/s-batch-{i:02d}", day + datetime.timedelta(seconds=30 * i))
    for i in range(19):  # 음성 대조군: 19개 무리는 무리가 아니다
        make(f"common/s-few-{i:02d}", day + datetime.timedelta(hours=4, seconds=30 * i))
    human = make("common/s-human", day + datetime.timedelta(hours=8), item_type="build_rule")
    auto = make("common/s-auto", day + datetime.timedelta(hours=9), item_type="build_rule")
    db_session.query(BrainChange).filter_by(id=auto.change_id).update({"decided_by": None})  # 저절로 반영(AutoLearn)은 비어 있다
    link(db_session, admin, "applies_to", human.item_key, "common/s-old", now=day + datetime.timedelta(hours=8, minutes=1))
    link(db_session, admin, "applies_to", auto.item_key, "common/s-few-00", now=day + datetime.timedelta(hours=9, minutes=1))
    db_session.commit()
    got = link_measures(db_session, viewer_of(admin), today=datetime.date(2026, 12, 2))["same_day_split"]
    assert got == {"user": {
        "old": {"new": 1, "linked": 0, "pct": 0},
        "batch": {"new": 20, "linked": 0, "pct": 0},
        "steady_auto": {"new": 1, "linked": 1, "pct": 100},
        "steady_human": {"new": 20, "linked": 2, "pct": 10},  # 사람 승인 한 개 + 19개 무리(대조군) 중 이어진 한 개
    }}
    total = link_measures(db_session, viewer_of(admin), today=datetime.date(2026, 12, 2))
    assert sum(r["new"] for r in got["user"].values()) == total["same_day"]["new"]  # 넷의 합 = 기존 칸


def _admin_user():
    return db_session.query(User).filter_by(username="lm_admin").one()


def test_recheck_links_matches_queue_total(who):
    # 끝(제품) 글만 바뀐 '적용'은 다시 볼 줄이 아니다(연결 수명 12절 Q2) — 옛 셈(판만 봄)은 큰 문짝을 1로 셌다
    measures = link_measures(db_session, who["admin"], today=TODAY)
    assert "changed_after_link" not in measures and (measures["recheck_links"], measures["retired_out"]) == (0, 0)
    later = NOW + datetime.timedelta(hours=3)
    fix = propose_update(db_session, key="common/m-rule-a", base_version=1, after={"text": "합성 큰 문짝은 여닫이 하나만"},
                         reason=REASON, proposer=Proposer.user(_admin_user().id), now=later, known="")
    apply_change(db_session, fix.id, actor=_admin_user(), now=later)  # 시작(규칙) 글이 바뀜 — 사람이 이은 연결
    db_session.commit()
    for viewer in (who["admin"], who["cs_mgr"]):
        assert link_measures(db_session, viewer, today=TODAY)["recheck_links"] == 1
    assert recheck_links_view(db_session, who["admin"], today=TODAY)["total"] == 1  # 다시 확인 칸과 같은 셈


def test_retired_out_count(who):
    later = NEXT_DAY + datetime.timedelta(hours=1)
    for key in ("common/m-late-rule", "common/m-old"):  # 나가는 연결이 있는 것 · 없는 것(대조군)
        made = propose_retire(db_session, key=key, base_version=1, reason=REASON, proposer=Proposer.user(_admin_user().id),
                              now=later)
        apply_change(db_session, made.id, actor=_admin_user(), now=later)
    db_session.commit()
    measures = link_measures(db_session, who["admin"], today=TODAY)
    assert (measures["retired_out"], measures["recheck_links"]) == (1, 1)


def test_quality_api_and_ontology_carry_the_new_fields_without_touching_old_ones(who, app):
    counts = quality_counts(db_session, who["admin"], today=TODAY)
    assert {"rules", "missing_total", "over_total", "retired_links", "off_list"} <= set(counts)
    assert counts["linking"] == link_measures(db_session, who["admin"], today=TODAY)
    summary = ontology_summary(db_session, who["admin"], today=TODAY)
    assert summary["cq"]["linked_pct"] == 55 and {"rows", "covered", "total"} <= set(summary["cq"])
    assert ontology_summary(db_session, who["admin"], today=TODAY, erp=True)["cq"]["linked_pct"] == 55
    assert _coverage({}, {})["linked_pct"] is None  # 셀 것이 없으면 값 없음
    before = db_session.query(BrainLink).count()
    link_measures(db_session, who["cs_mgr"], today=TODAY)
    assert db_session.query(BrainLink).count() == before  # 읽기만


def test_rules_sort_by_real_usage_not_the_dead_column(app):
    admin = person(db_session, "lm_usage_admin")
    create(db_session, admin, "product_line/lm-1", brand="LAHOM", name="합성 쓰임 장")
    for key in ("common/lm-spec-a", "common/lm-spec-b"):
        create(db_session, admin, key, item_type="spec", name=f"합성 규격 {key[-1]}", payload={"value": 18, "unit": "mm"})
        link(db_session, admin, "applies_to", key, "product_line/lm-1")
    db_session.commit()
    day = datetime.date(2026, 11, 2)
    viewer = viewer_of(admin)

    def order():
        found = [r.key for r in _rules(db_session, ["product_line/lm-1"], "LAHOM", day)["product_line/lm-1"]]
        followed = [r.key for _end, r in _linked(db_session, "applies_to", ["product_line/lm-1"], near=BrainLink.to_key,
                                                 far=BrainLink.from_key, types=RULE_TYPES, brand="LAHOM", day=day)]
        examples = [e["key"] for e in ontology_type(db_session, viewer, "spec", today=day)["examples"]]
        return found, followed, examples

    assert order() == (["common/lm-spec-a", "common/lm-spec-b"],) * 3  # 세기 전 — 키 순(대조군)
    for _ in range(3):
        count_reads(db_session, ["common/lm-spec-b"], READER_CS, now=NOW)
    db_session.commit()
    assert order() == (["common/lm-spec-b", "common/lm-spec-a"],) * 3
    used = _rules(db_session, ["product_line/lm-1"], "LAHOM", day)["product_line/lm-1"][0]
    assert used.usage == 3


def test_ontology_summary_carries_unlinked_and_violation_counts(who):
    from foms.services.brain.interfaces import INTERFACES, violations

    health = ontology_summary(db_session, who["admin"], today=TODAY)["health"]
    assert health["unlinked"] == link_measures(db_session, who["admin"], today=TODAY)["unlinked"] == 5  # 외톨이 5, 이어진 6
    broken = {name: len(keys) for name, keys in violations(db_session, today=TODAY).items()}
    assert health["violations"] == broken and health["violations_total"] == sum(broken[i.name] for i in INTERFACES if i.enforced)
    # '단계 없음'(Staged)은 강제가 아니라 위반 합계에 넣지 않는다
    assert any(not i.enforced for i in INTERFACES)
    cs = ontology_summary(db_session, who["cs_mgr"], today=TODAY)["health"]["unlinked"]
    assert cs == 6  # 보는 사람 범위를 따른다


def test_same_day_since_fix_counts_only_steady_items_born_from_day_link_start(app):
    # 고친 효과는 낮 잇기를 켠 날(12-12)부터 생긴 평소 지식만 센다 — 옛 지식이 창 밖으로 빠져 오르는 숫자에 속지 않게
    admin = person(db_session, "lm_since_admin")
    before = datetime.datetime(2026, 12, 11, 3, 0)  # 12-11 한국 12시 — 켜기 전(대조군)
    after = datetime.datetime(2026, 12, 12, 3, 0)  # 12-12 한국 12시 — 켠 뒤
    old_one = create(db_session, admin, "common/f-before", now=before)
    fresh = create(db_session, admin, "common/f-after", now=after, item_type="build_rule")
    create(db_session, admin, "common/f-alone", now=after + datetime.timedelta(hours=1), item_type="build_rule")
    for i in range(20):  # 켠 뒤라도 몰아 넣은 묶음은 세지 않는다(대조군)
        create(db_session, admin, f"common/f-batch-{i:02d}", now=after + datetime.timedelta(hours=2, seconds=30 * i),
               item_type="build_rule")
    link(db_session, admin, "applies_to", fresh.item_key, old_one.item_key, now=after + datetime.timedelta(minutes=5))
    link(db_session, admin, "applies_to", "common/f-batch-00", old_one.item_key, now=after + datetime.timedelta(hours=3))
    db_session.commit()
    got = link_measures(db_session, viewer_of(admin), today=datetime.date(2026, 12, 13))
    assert got["same_day_since_fix"] == {"user": {"new": 2, "linked": 1, "pct": 50}}
    assert got["same_day_split"]["user"]["batch"]["new"] == 20  # 묶음은 나눔 칸에만 있다


def _kst(month, day, hour, minute=0):
    """한국 시각 → UTC naive(저장 꼴)."""
    return datetime.datetime(2026, month, day, hour, minute) - datetime.timedelta(hours=9)


def test_day_link_effect_counts_before_and_after_by_maker_and_lane(app):
    # 낮 연결 켜기 전(11-27 ~ 12-11) · 켠 뒤(12-12 ~ 오늘) 비교 — 사람 승인(human)과 AI 바로 반영(auto)을 가른다
    admin = person(db_session, "lm_effect_admin")
    create(db_session, admin, "common/e-target", now=datetime.datetime(2026, 11, 20, 1, 0))
    create(db_session, admin, "common/e-term", item_type="term", now=datetime.datetime(2026, 11, 20, 1, 0))

    def human(key, when, tie=None, **extra):
        item = create(db_session, admin, key, item_type=extra.pop("item_type", "build_rule"), now=when, **extra)
        if tie is not None:
            kind, end = ("broader", "common/e-term") if item.item_type == "term" else ("applies_to", "common/e-target")
            link(db_session, admin, kind, key, end, now=tie)
        return item

    def auto(key, when, tie=None, by="agent:cs_handoff_learning", **extra):
        item = human(key, when, tie, **extra)
        item.created_by = by
        db_session.query(BrainChange).filter_by(id=item.change_id).update({"decided_by": None})  # 사람 승인 없이 바로 반영
        return item

    same = datetime.timedelta(minutes=5)
    next_day = datetime.timedelta(days=1)
    # 사람 승인 — 켜기 전: 경계 11-27 첫날 · 12-11 끝날(밤 11시) 포함, 11-26 은 기간 앞
    human("common/h-b-first", _kst(11, 27, 10), _kst(11, 27, 10) + same)  # 그날 이어짐
    human("common/h-b-mid", _kst(12, 1, 10), _kst(12, 1, 10) + same)  # 그날 이어짐
    human("common/h-b-mid2", _kst(12, 1, 11))  # 안 이어짐
    human("common/h-b-last", _kst(12, 11, 23))  # 12-11 밤 11시 — 켜기 전 마지막 날
    human("common/h-before-range", _kst(11, 26, 23, 30), _kst(11, 26, 23, 35))  # 기간 앞 — 세지 않음
    human("common/h-night-b", _kst(12, 2, 3), _kst(12, 2, 3) + same)  # 0~7시 승인 — 세지 않음
    # 사람 승인 — 켠 뒤
    human("common/h-a-first", _kst(12, 12, 10), _kst(12, 12, 10) + same)  # 그날 이어짐
    human("common/h-a-next", _kst(12, 14, 10), _kst(12, 14, 10) + next_day)  # 다음 날 이어짐 — 그날 아님
    human("common/h-night-a", _kst(12, 12, 3), _kst(12, 12, 3) + same)  # 0~7시 승인 — 세지 않음(12-12 새벽)
    human("common/h-term", _kst(12, 13, 10), _kst(12, 13, 10) + same, item_type="term")  # 넷 밖 종류 — 세지 않음
    human("common/h-future", _kst(12, 15, 10))  # 오늘(12-14) 뒤 — 세지 않음
    # AI 바로 반영 — 12-11 생은 켜기 전, 12-12 부터는 켠 뒤
    auto("common/a-b-1211", _kst(12, 11, 10), _kst(12, 11, 10) + same)
    auto("common/a-b-1210", _kst(12, 10, 10))
    auto("common/a-before-range", _kst(11, 26, 23, 30), _kst(11, 26, 23, 35))
    auto("common/a-a-1212", _kst(12, 12, 10), _kst(12, 12, 10) + same)
    auto("common/a-a-1213", _kst(12, 13, 10))
    for i in range(20):  # 몰아 넣은 묶음 — 세지 않음
        auto(f"common/a-batch-{i:02d}", _kst(12, 13, 15) + datetime.timedelta(seconds=30 * i), _kst(12, 13, 16))
    auto("common/a-term", _kst(12, 13, 12), _kst(12, 13, 12) + same, item_type="term")  # 넷 밖 종류 — 비교 줄에도 안 셈
    only_user = human("common/u-written", _kst(12, 13, 11), _kst(12, 13, 11) + same)  # 사람이 직접 쓴 것 — auto 에 안 섞임
    db_session.query(BrainChange).filter_by(id=only_user.change_id).update({"decided_by": None})
    db_session.commit()

    got = link_measures(db_session, viewer_of(admin), today=datetime.date(2026, 12, 14))["day_link_effect"]
    assert set(got) == {"agent:cs_handoff_learning", "user"}
    cell = lambda new, linked, pct, days: {"new": new, "linked": linked, "pct": pct, "days": days}  # noqa: E731
    empty = cell(0, 0, None, 0)
    assert got["user"]["human"] == {"before": cell(4, 2, 50, 3), "after": cell(2, 1, 50, 2)}
    assert got["user"]["auto"] == {"before": empty, "after": empty}  # 사람이 쓴 것은 auto 가 아니다
    assert got["agent:cs_handoff_learning"]["auto"] == {"before": cell(2, 1, 50, 2), "after": cell(2, 1, 50, 2)}
    assert got["agent:cs_handoff_learning"]["human"] == {"before": empty, "after": empty}
    assert link_measures(db_session, viewer_of(admin), today=datetime.date(2026, 12, 14))["same_day"]["days"] == 30  # 옛 칸 그대로


def test_day_link_effect_follows_cs_agent_source_types_and_night_hours():
    # brain 이 cs_agent 를 부르면 거꾸로 기대는 길이라 값을 따로 두고 여기서 같음을 묶는다
    from foms.services.brain import quality
    from foms.services.brain.quality_day_effect import DAY_LINK_START, DAY_SOURCE_TYPES, NIGHT_HOURS
    from foms.services.cs_agent.handoff_learning import WINDOW_HOURS
    from foms.services.cs_agent.handoff_learning_link_born import SOURCE_TYPES

    assert DAY_SOURCE_TYPES == SOURCE_TYPES and NIGHT_HOURS == WINDOW_HOURS
    assert quality.DAY_LINK_START == DAY_LINK_START == datetime.date(2026, 12, 12)
