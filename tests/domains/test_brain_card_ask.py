"""카드마다 '질문 하나 · 예 / 아니요 / 모르겠음' — 서버가 내려 주는 ``ask``(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md``).

- 칸마다 물음 한 줄(① 이름표 · ② 넣기 / 고치기 / 금액 · ④ 같은 내용 · ⑥ 연결 · ⑥ 다시 보기 · ③ 모르겠음만).
- 예 · 아니요가 부를 길(``act`` · ``pick``) · 아니요 까닭 두세 문장이 모두 거절 까닭 한 줄 관문을 지나고 코드 ``other`` 로 받아진다.
- 고를 곳(``chain``)은 사장님만 · 고칠 곳(``edit``)은 항목 화면 주소.
합성 계정 · 합성 지식만(네트워크 0).
"""

from __future__ import annotations

import pytest

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.card_ask import REASONS, ask_of, push_unsure_last
from foms.services.brain.decide import reject_decision
from foms.services.brain.inbox import inbox
from foms.services.brain.proposals import Proposer, propose_create, propose_link, propose_update
from foms.services.brain.reject_notes import MAX_LINE, MIN_LINE, clean_line
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_object
from tests.support.brain_card_polish_support import (
    LATER, MEASURE, POLICY, RULE, SLIDE, STEP, SWING, polish_world, recheck_card, rule_link,
)
from tests.support.brain_support import NOW, REASON, create, values


@pytest.fixture
def world(app):
    out = polish_world(db_session)
    db_session.commit()
    return out


def _cards(world, viewer=None):
    got = inbox(db_session, viewer_of(viewer or world["admin"]), now=LATER)["cards"]
    return {c["main"]["id"]: c for c in got}


def _update(world, key, after):
    row = current_object(db_session, key)
    made = propose_update(db_session, key=key, base_version=row.version, after=after, reason=REASON,
                          proposer=Proposer.user(world["admin"].id), now=NOW, known="")
    db_session.commit()
    return made.id


def test_names_card_asks_the_new_name(world):
    card = _update(world, SLIDE, {"payload": {"pref_label": "합성 미닫이장"}})
    got = _cards(world)[card]
    assert got["bin"] == "names"
    ask = got["ask"]
    assert ask["question"] == "「합성 슬라이딩장」을 앞으로 「합성 미닫이장」이라고 부를까요?"
    assert ask["yes"] == {"act": "apply", "pick": None, "label": "예"}
    assert ask["no"]["act"] == "reject" and ask["no"]["reasons"] == list(REASONS["names"])
    assert ask["unsure"] is True and ask["chain"] == []
    assert ask["edit"] == {"where": "item", "href": f"/brain/items/{SLIDE}"}


def test_names_card_asks_about_an_extra_alias(world):
    card = _update(world, SLIDE, {"payload": {"aliases": ["합성 미닫이"]}})
    assert _cards(world)[card]["ask"]["question"] == "「합성 슬라이딩장」을 「합성 미닫이」라고도 부를까요?"


def test_content_card_questions_by_operation(world):
    text = _update(world, RULE, {"text": "합성 슬라이딩장은 천장이 높으면 높이 추가가 붙어요."})
    assert _cards(world)[text]["ask"]["question"] == "이렇게 고칠까요?"
    assert _cards(world)[text]["ask"]["edit"] == {"where": "text", "href": f"/brain/items/{RULE}"}
    made = propose_create(db_session, key="common/ask-new", brand="COMMON", layer="common", item_type="product_line",
                          values=values("합성 새 지식"), reason=REASON,
                          proposer=Proposer.user(world["admin"].id), now=NOW, known="")
    db_session.commit()
    new = _cards(world)[made.id]["ask"]
    assert new["question"] == "이 내용을 회사 지식에 넣을까요?"
    assert new["yes"]["act"] == "apply" and new["no"]["act"] == "reject" and new["no"]["reasons"] == list(REASONS["content"])


def _loose(op, fields, **kw):
    """저장하지 않은 제안 줄 — 금액 칸은 사람 제안으로는 못 넣어(틀에 없다) 옮기기(import) 꼴로 직접 짠다."""
    return BrainChange(op=op, item_type="product_line", item_key="common/ask-price", fields=fields, link_kind=None,
                       proposed_by="import", action="propose_edit", status="open", **kw)


@pytest.mark.parametrize("before, after, want", [
    ({"price_30cm": 40000}, {"price_30cm": 45000}, "45,000원이 맞습니까?"),
    ({"price_30cm": 45000, "price_unit": "30cm"}, {"price_30cm": 45000, "price_unit": "1cm"}, "이렇게 고칠까요?"),  # 금액은 그대로
    ({"price_30cm": 40000}, {"price_30cm": "열두 자"}, "이렇게 고칠까요?"),  # 숫자가 아니면 금액 없는 물음
    (None, {"price_1m": "1,250,000"}, "1,250,000원이 맞습니까?"),
])
def test_amount_goes_into_the_question_only_when_money_changes(before, after, want):
    fields = {"payload": {"before": before, "after": after}}
    op = "update" if before else "create"
    got = ask_of(_loose(op, fields), {}, "합성 제품")
    assert got["question"] == want
    assert got["yes"]["act"] == "apply" and got["no"]["act"] == "reject"


def test_mark_card_asks_if_the_same_text_is_written_twice(world):
    create(db_session, world["admin"], "common/ask-depth", item_type="spec", name="합성 깊이", payload={"value": 1, "unit": "mm"})
    made = propose_link(db_session, op="link_add", kind="copy_in", from_key="common/ask-depth", to_key="macro:m100",
                        reason=REASON, proposer=Proposer.user(world["admin"].id), now=NOW,
                        values={"payload": {"checked_at": "2026-11-01"}})
    db_session.commit()
    got = _cards(world)[made.id]
    assert got["bin"] == "mark"
    assert got["ask"]["question"].endswith("에도 똑같이 적혀 있습니까?") and got["ask"]["question"].startswith("「합성 깊이」의 내용이")
    assert got["ask"]["no"]["reasons"] == list(REASONS["mark"])
    assert got["ask"]["edit"] == {"where": "item", "href": "/brain/items/common/ask-depth"}


def test_rules_link_card_has_choices_as_a_chain(world):
    card = rule_link(db_session, "applies_to", RULE, SLIDE).id
    db_session.commit()
    ask = _cards(world)[card]["ask"]
    assert ask["question"] == "「합성 높이 추가비」 규칙을 「합성 슬라이딩장」에 적용하는 게 맞습니까?"
    assert ask["yes"] == {"act": "pick", "pick": "this", "label": "예"}
    assert ask["no"] == {"act": "reject", "pick": None, "reasons": list(REASONS["rules"])}
    assert [c["key"] for c in ask["chain"]] == [SWING]
    assert ask["chain"][0]["question"] == "그러면 「합성 여닫이장」과는 맞습니까?"
    assert set(ask["chain"][0]) == {"key", "label", "question"}
    step = rule_link(db_session, "at_step", POLICY, STEP).id  # 공정 단계 잇기는 다른 공정 단계가 고를 곳
    db_session.commit()
    assert [c["key"] for c in _cards(world)[step]["ask"]["chain"]] == [MEASURE]


def test_recheck_card_keeps_or_drops(world):
    card = recheck_card(db_session, world["measure"]).id
    ask = _cards(world)[card]["ask"]
    assert ask["question"] == "「합성 높이 추가비」와 「합성 슬라이딩장」을 연결한 것이 지금도 맞습니까?"
    assert ask["yes"] == {"act": "pick", "pick": "keep", "label": "예"}
    assert ask["no"] == {"act": "pick", "pick": "drop", "reasons": list(REASONS["recheck"])}


def test_decide_card_only_offers_unsure(world):
    made = propose_create(db_session, key="conflict/ask-three", brand="COMMON", layer="cs", item_type="conflict",
                          values=values("두 곳에 다르게 적혀 있어요", text="바깥 글과 회사 지식이 달라요"), reason=REASON,
                          proposer=Proposer.user(world["admin"].id), now=NOW, known="",
                          evidence=["plan:synth#ask", f"about:{RULE}"])
    db_session.commit()
    got = _cards(world)[made.id]
    assert got["bin"] == "decide"
    assert got["ask"] == {"question": None, "yes": None, "no": None, "unsure": True, "chain": [], "edit": None}


def test_every_reason_is_a_valid_reject_note_and_reject_accepts_it(world):
    for bin_, lines in REASONS.items():
        assert 2 <= len(lines) <= 3, bin_
        for line in lines:
            assert clean_line(line) == line and MIN_LINE <= len(line) <= MAX_LINE
    card = _update(world, RULE, {"text": "합성 슬라이딩장은 높이 추가가 붙어요."})
    reason = _cards(world)[card]["ask"]["no"]["reasons"][0]
    reject_decision(db_session, card, actor=world["admin"], code="other", note=reason, now=LATER)
    db_session.commit()
    db_session.expire_all()
    closed = db_session.get(BrainChange, card)
    assert (closed.status, closed.reject_code) == ("rejected", "other") and closed.gates["decision"]["note"] == reason


def test_reject_without_note_is_still_accepted(world):
    card = _update(world, RULE, {"text": "합성 슬라이딩장은 높이 추가가 붙어요."})
    reject_decision(db_session, card, actor=world["admin"], code="other", now=LATER)
    db_session.commit()
    assert db_session.get(BrainChange, card).status == "rejected"


def test_push_unsure_last_keeps_order():
    cards = [{"id": 1, "unsure": True}, {"id": 2, "unsure": False}, {"id": 3}, {"id": 4, "unsure": True}]
    assert [c["id"] for c in push_unsure_last(cards)] == [2, 3, 1, 4]


def test_ask_of_never_raises_on_missing_view(world):
    card = _update(world, RULE, {"text": "합성 글을 바꿔요."})
    change = db_session.get(BrainChange, card)
    got = ask_of(change, {}, "합성 높이 추가비")
    assert got["question"] and got["yes"]["act"] == "apply" and got["chain"] == []
