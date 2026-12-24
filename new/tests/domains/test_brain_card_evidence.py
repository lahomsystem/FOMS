"""카드 다듬기 2단계 2 · 3 — 근거 한 줄 · 고를 곳(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md``).

- 근거 한 줄: ㉮ 가린 상담 글에서 대상 이름이 든 문장 → ㉯ 시작 지식 글의 문장 → ㉰ "지식 글에 「끝」 이름은 없어요." · 80자에서
  이름 앞뒤를 남겨 자름 · 가림 · 한자 관문에 걸린 문장은 고르지 않는다.
- 고를 곳: 허용 짝 · 같은 브랜드나 공통 · 아직 안 이어짐 · 열린 같은 짝 없음 · 은퇴 아님, 많아야 둘.
- 카드 수와 상관없이 질의 수가 같다(카드마다 따로 읽지 않는다).
합성 지식 · 합성 상담 글만(꾸민 전화번호 꼴 하나 — 가림 관문 시험).
"""

from __future__ import annotations

import types

import pytest
from sqlalchemy import event

from db import db_session
from foms.services.brain.apply import apply_change
from foms.services.brain.card_evidence import PROOF_MAX, card_bits, link_choices, proof_of
from foms.services.brain.inbox import inbox
from foms.services.brain.proposals import Proposer, propose_retire
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_object
from tests.support.brain_card_polish_support import (
    LATER, POLICY, RULE, SLIDE, STEP, SWING, case_turn, polish_world, rule_link,
)
from tests.support.brain_merge_support import lahom
from tests.support.brain_support import NOW, REASON, create

CASE_LINE = "합성 슬라이딩장은 천장이 높으면 높이 추가가 붙어요."


@pytest.fixture
def world(app):
    out = polish_world(db_session)
    db_session.commit()
    return out


def _main(world, change_id):
    cards = inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"]
    return next(c["main"] for c in cards if c["main"]["id"] == change_id)


def _obj(name, text="", **extra):
    return types.SimpleNamespace(name=name, text=text, payload=extra.pop("payload", {}), item_key=extra.pop("key", "x/y"),
                                 **extra)


def test_proof_prefers_masked_case_sentence_naming_target(world):
    turn = case_turn(db_session, staff="안녕하세요 고객님. " + CASE_LINE, question="합성 높이가 높은데 괜찮을까요?")
    card = rule_link(db_session, "applies_to", RULE, SLIDE, evidence=[f"case:{turn}"]).id
    db_session.commit()
    assert _main(world, card)["proof"] == {"from": "case", "text": CASE_LINE}


def test_proof_falls_back_to_source_sentence(world):
    card = rule_link(db_session, "applies_to", RULE, SWING).id
    db_session.commit()
    assert _main(world, card)["proof"] == {"from": "item", "text": "합성 여닫이장은 따로 봐요."}


def test_proof_hidden_for_kind_without_name_reason(world):
    card = rule_link(db_session, "at_step", POLICY, STEP).id  # 단계 이름이 글에 나올 까닭이 없다 — 헛경고를 내지 않는다
    db_session.commit()
    assert "proof" not in _main(world, card)


def test_proof_hidden_when_gate_fails(world):
    turn = case_turn(db_session, staff="합성 슬라이딩장 문의는 010-1234-5678 로 주세요.")
    card = rule_link(db_session, "applies_to", RULE, SLIDE, evidence=[f"case:{turn}"]).id
    db_session.commit()
    assert _main(world, card)["proof"]["from"] == "item"  # 걸린 상담 문장은 고르지 않고 지식 글로
    link = types.SimpleNamespace(op="link_add", fields={}, link_kind="applies_to")
    hanja = "합성 슬라이딩장은 " + chr(0x5B57) + " 이에요."
    got = proof_of(link, _obj("규칙", hanja), _obj("합성 슬라이딩장"), [])
    assert got == {"from": "none", "text": "「규칙」 글에는 「합성 슬라이딩장」 이야기가 없습니다. 둘이 정말 관계가 있는지 봐 주세요."}


def test_proof_cut_to_80_keeps_name():
    link = types.SimpleNamespace(op="link_add", fields={}, link_kind="applies_to")
    long = "합성 앞 글이 아주 길게 이어져요 " * 4 + "합성 슬라이딩장 은 높이 추가가 붙어요 " + "합성 뒤 글도 길어요 " * 4 + "끝."
    got = proof_of(link, _obj("규칙", long), _obj("합성 슬라이딩장"), [])
    assert got["from"] == "item" and len(got["text"]) <= PROOF_MAX and "합성 슬라이딩장" in got["text"]
    assert got["text"].startswith("…") and got["text"].endswith("…")
    plain = types.SimpleNamespace(op="update", fields={"text": {"after": "합성 문 높이 추가 안내 붙어요"}})
    assert proof_of(plain, None, None, ["합성 문 높이 추가가 붙어요 맞아요."]) == {"from": "case",
                                                                         "text": "합성 문 높이 추가가 붙어요 맞아요."}
    assert proof_of(plain, None, None, ["합성 다른 이야기예요."]) is None  # 겹치는 낱말이 둘 안이면 줄이 없다


def _wide_rule(world, more: str = ""):
    admin = world["admin"]
    create(db_session, admin, "lahom/cp-fold", name="합성 아주 긴 접이식 장", brand="LAHOM")
    lahom(db_session, admin, "lahom/cp-rule-wide", item_type="price_rule", name="합성 넓은 규칙", checked_at="2026-11-01",
          text="합성 슬라이딩장 · 합성 여닫이장 · 합성 아주 긴 접이식 장 · 합성 하우드장 · 합성 실측 이야기예요." + more)
    card = rule_link(db_session, "applies_to", "lahom/cp-rule-wide", SLIDE)
    db_session.commit()
    return card


def test_choices_allowed_pairs_same_brand_max_two(world):
    card = _wide_rule(world)
    got = link_choices(db_session, card, current_object(db_session, card.link_from), LATER.date())
    assert [c["key"] for c in got] == ["lahom/cp-fold", SWING]  # 긴 이름 먼저 · 둘까지 · 하우드 · 공정 단계 · 지금 끝 없음
    assert got[0] == {"key": "lahom/cp-fold", "label": "합성 아주 긴 접이식 장", "type": "product_line"}
    assert _main(world, card.id)["choices"] == got  # 화면과 승인이 같은 함수


def test_choices_skip_linked_retired_open(world):
    admin = world["admin"]
    create(db_session, admin, "lahom/cp-linked", name="합성 이어진 장", brand="LAHOM")
    card = _wide_rule(world, " 합성 이어진 장도 있어요.")
    start = card.link_from
    choices = lambda: [c["key"] for c in link_choices(db_session, card, current_object(db_session, start), LATER.date())]
    assert set(choices()) <= {"lahom/cp-fold", SWING, "lahom/cp-linked"} and len(choices()) == 2  # 대조군 — 셋 모두 후보
    linked = rule_link(db_session, "applies_to", start, "lahom/cp-linked")
    apply_change(db_session, linked.id, actor=admin, now=NOW)  # 이미 이어짐
    rule_link(db_session, "applies_to", start, SWING)  # 같은 짝 열린 제안
    retire = propose_retire(db_session, key="lahom/cp-fold", base_version=1, reason=REASON, proposer=Proposer.user(admin.id),
                            now=NOW)
    apply_change(db_session, retire.id, actor=admin, now=NOW)  # 은퇴
    db_session.commit()
    assert choices() == []


def test_choices_pool_leaves_out_situation_group(world):
    from foms.services.brain.card_evidence import _pool

    admin = world["admin"]
    create(db_session, admin, "situation/group-cs-common", item_type="situation", layer="cs", name="합성 전체 공통",
           text="합성 묶음 글.")
    create(db_session, admin, "situation/cs-plain", item_type="situation", layer="cs", name="합성 보통 상황", text="합성 상황 글.")
    db_session.commit()
    keys = {row.item_key for row in _pool(db_session, LATER.date())}
    assert "situation/group-cs-common" not in keys and "situation/cs-plain" in keys  # 대조군: 보통 상황은 후보


def test_inbox_evidence_batch_query_count(world):
    turn = case_turn(db_session, staff=CASE_LINE)
    first = [rule_link(db_session, "applies_to", RULE, SLIDE, evidence=[f"case:{turn}"])]
    db_session.commit()
    viewer = viewer_of(world["admin"])
    bind = db_session.get_bind()
    count = {"n": 0}

    def tick(*_args, **_kwargs):
        count["n"] += 1

    def run(changes):
        rows = [(c, current_object(db_session, c.link_from)) for c in changes]
        count["n"] = 0
        event.listen(bind, "before_cursor_execute", tick)
        try:
            card_bits(db_session, viewer, rows, LATER)
        finally:
            event.remove(bind, "before_cursor_execute", tick)
        return count["n"]

    one = run(first)
    more = first + [rule_link(db_session, "applies_to", RULE, SWING, evidence=[f"case:{turn}"]),
                    rule_link(db_session, "at_step", POLICY, STEP)]
    db_session.commit()
    assert one > 0 and run(more) == one  # 카드가 늘어도 질의 수는 그대로
