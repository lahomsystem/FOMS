"""카드 다듬기 2단계 5 — 카드 차례 = (1 + 쓰인 횟수) × 위험(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md``).

- 위험 3(가격 규칙 · 사장님 결정 · 상용구 · 값 출처 · 수량 표 · 같이 못 함 · 꼭 같이) · 2(정책 · 규격 · 제작 조건 · 도면 규칙) · 1.
- 사람이 올린 카드는 먼저 · 같은 값이면 오래된 것 먼저 · 금액에 닿는 잇기가 낱말 잇기보다 앞.
- AI 주 자리 고르기(:func:`.inbox.shown_ai_ids`)도 같은 값.
합성 계정 · 합성 지식만.
"""

from __future__ import annotations

import pytest
from sqlalchemy import update

from db import db_session
from foms.persistence.brain.models import BrainObject
from foms.services.brain import inbox as inbox_module
from foms.services.brain.card_rank import order_key, rank, risk
from foms.services.brain.inbox import inbox, shown_ai_ids
from foms.services.brain.proposals import Proposer, propose_update
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import is_current
from tests.support.brain_card_polish_support import LATER, RULE, SLIDE, polish_world, rule_link
from tests.support.brain_merge_support import lahom
from tests.support.brain_support import NOW, REASON, create

TERM, FACT = "lahom/cp-term-height", "lahom/cp-fact-height"


@pytest.fixture
def world(app):
    out = polish_world(db_session)
    create(db_session, out["admin"], TERM, item_type="term", name="합성 높이 낱말", brand="LAHOM")
    lahom(db_session, out["admin"], FACT, item_type="fact", name="합성 높이 사실", text="합성 높이 낱말을 써요.")
    db_session.commit()
    return out


def test_rank_is_usage_plus_one_times_risk():
    assert [risk("price_rule"), risk("owner_decision"), risk("template"), risk("fact", "value_from", None),
            risk("fact", "requires", "option")] == [3, 3, 3, 3, 3]
    assert [risk("policy"), risk("spec"), risk("build_rule"), risk("drawing_rule"), risk("fact", "uses", "spec")] == [2] * 5
    assert [risk("fact"), risk("fact", "applies_to", "option"), risk("situation", "at_step", "process_step")] == [1, 1, 1]
    assert risk("policy", "refines", "price_rule") == 3  # 연결은 세 값 가운데 큰 값
    assert [rank(0, 3), rank(4, 1), rank(None, 2), rank(-5, 2)] == [3, 5, 2, 2]


def _card(i, *, ai, usage, kind=None, item_type="fact", created="2026-11-02 10:00", action=None):
    return {"id": i, "type": item_type, "usage_count": usage,
            "main": {"id": i, "ai": ai, "action": action, "created_at": created, "link": {"kind": kind} if kind else None}}


def test_people_cards_first():
    cards = [_card(1, ai=True, usage=50, item_type="price_rule"), _card(2, ai=False, usage=0, created="2026-11-03 10:00"),
             _card(3, ai=False, usage=0, action="import", item_type="price_rule"), _card(4, ai=False, usage=0)]
    ordered = [c["id"] for c in sorted(cards, key=lambda c: order_key(c, {}))]
    assert ordered == [4, 2, 1, 3]  # 사람(오래된 순) → 차례 값(옮기기 묶음은 사람이 아니다) — 같은 값이면 오래된 것


def test_money_links_before_word_links(world):
    words = rule_link(db_session, "uses", FACT, TERM, now=NOW).id  # 먼저 만든 낱말 잇기(위험 1)
    money = rule_link(db_session, "applies_to", RULE, SLIDE, now=LATER).id  # 뒤에 만든 가격 규칙 잇기(위험 3)
    db_session.commit()
    cards = [c["main"]["id"] for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"] if c["bin"] == "rules"]
    assert cards == [money, words]
    db_session.execute(update(BrainObject).where(BrainObject.item_key == FACT, is_current(BrainObject))
                       .values(usage_count=5))  # 쓰임이 많으면 앞으로((1 + 5) × 1 > (1 + 0) × 3)
    db_session.commit()
    cards = [c["main"]["id"] for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"] if c["bin"] == "rules"]
    assert cards == [words, money]


def _ai_edit(key, text):
    change = propose_update(db_session, key=key, base_version=1, after={"text": text}, reason=REASON,
                            proposer=Proposer.user(1), now=NOW, known="")
    change.proposed_by = "agent:cs_photo"  # 주 상한을 받는 AI 제안(관문은 이 시험의 몫이 아니다)
    db_session.flush()
    return change.id


def test_shown_ai_ids_use_same_rank(world, monkeypatch):
    word = _ai_edit(TERM, "합성 높이 낱말 새 뜻")  # 위험 1 · 쓰임 1 → 2
    money = _ai_edit(RULE, "합성 높이 추가비 새 글")  # 위험 3 · 쓰임 0 → 3
    db_session.execute(update(BrainObject).where(BrainObject.item_key == TERM, is_current(BrainObject)).values(usage_count=1))
    db_session.commit()
    monkeypatch.setattr(inbox_module, "AI_WEEKLY_CAP", 1)  # 층마다 한 자리 — 차례 값 큰 것 하나만
    assert shown_ai_ids(db_session, LATER) == [money]
    cards = [c["main"]["id"] for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"] if c["main"]["ai"]]
    assert cards == [money] and word not in cards
