"""카드 다듬기 2단계 — ⑥ 연결 카드 한 장씩 · 고르기 한 번에 저장(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md``
2단계 1 · 3 · 4).

- 이것(승인) · 다른 곳(고른 끝 연결을 넣고 처음 제안은 거절로 닫음) · 둘 다(두 연결 + '언제' 한 줄).
- 고른 끝은 서버가 다시 센 고를 곳 안이어야 · 하나라도 막히면 모두 되돌린다 · 사장님만.
- ⑥ 은 넓은 묶음 밖 · 한꺼번에 승인이 ⑥ 연결 · 다시 보기 카드를 통째 거절 · 연결 카드는 등급 B 확인 칸 없음.
- 다른 곳을 고른 뒤 [되돌리기] — 처음 제안을 다시 열고 넣은 연결을 뺀다. 밤 배우기는 고르며 닫힌 짝을 다시 안 낸다.
합성 계정 · 합성 지식만(네트워크 0).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain import link_pick as lp
from foms.services.brain.access import wide_bins
from foms.services.brain.decide import PICK_OTHER_ACTION, apply_decision, bulk_apply, reopen_decision
from foms.services.brain.errors import BrainPermissionError, BrainShapeError, BrainTargetError
from foms.services.brain.inbox import inbox
from foms.services.brain.inbox_bins import ADMIN_WIDE_BINS
from foms.services.brain.proposals import Proposer, propose_update
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link
from foms.services.cs_agent.handoff_learning_link import asked_before
from tests.support.brain_card_polish_support import (
    HAUD_LINE, LATER, MEASURE, POLICY, RULE, SLIDE, STEP, SWING, polish_world, recheck_card, rule_link,
)
from tests.support.brain_support import NOW, REASON


@pytest.fixture
def world(app):
    out = polish_world(db_session)
    db_session.commit()
    return out


def _link(kind="applies_to", start=RULE, end=SLIDE):
    change = rule_link(db_session, kind, start, end)
    db_session.commit()
    return change.id


def _pick(world, change_id, choice, **kwargs):
    out = lp.pick(db_session, change_id, actor=world["admin"], pick=choice, base_version=None, now=LATER, **kwargs)
    db_session.commit()
    db_session.expire_all()
    return out


def _live(start, end, kind="applies_to"):
    return current_link(db_session, kind, start, end)


def test_pick_this_applies_original(world):
    card = _link()
    out = _pick(world, card, "this", view_ms=2100)
    closed = db_session.get(BrainChange, card)
    assert out == {"change_id": card, "pick": "this"} and closed.status == "applied" and closed.decided_action == "apply"
    assert _live(RULE, SLIDE) is not None and "decision" not in closed.gates  # '이것'은 보통 승인 — 결정 칸 없음


def test_pick_other_closes_original_adds_chosen(world):
    card = _link()
    out = _pick(world, card, "other", to=SWING, note="합성 여닫이장에 걸어야 해요")
    closed = db_session.get(BrainChange, card)
    assert (closed.status, closed.reject_code, closed.decided_action) == ("rejected", "other", PICK_OTHER_ACTION)
    assert closed.gates["decision"] == {"pick": "other", "note": "합성 여닫이장에 걸어야 해요", "to": SWING}
    assert _live(RULE, SLIDE) is None and _live(RULE, SWING).change_id == out["added"]
    added = db_session.get(BrainChange, out["added"])
    assert added.proposed_by == f"user:{world['admin'].id}" and added.action == "link_pick" and added.status == "applied"


def test_pick_both_adds_two_links_with_when(world):
    card = _link()
    out = _pick(world, card, "both", to=SWING, when="합성 천장이 높을 때")
    assert db_session.get(BrainChange, card).gates["decision"] == {"pick": "both", "to": SWING, "when": "합성 천장이 높을 때"}
    first, second = _live(RULE, SLIDE), _live(RULE, SWING)
    assert first.payload["when"] == second.payload["when"] == "합성 천장이 높을 때" and second.change_id == out["added"]
    plain = _link("at_step", POLICY, STEP)
    with pytest.raises(BrainShapeError):  # 고를 곳 밖 끝(공정 단계 잇기에 제품 라인)으로는 둘 다가 안 된다
        lp.pick(db_session, plain, actor=world["admin"], pick="both", to=SWING, now=LATER)


def test_pick_other_key_must_be_server_choice(world):
    card = _link()
    for bad in (HAUD_LINE, MEASURE, SLIDE, None, "lahom/nope"):  # 하우드 · 허용 짝 밖 · 지금 끝 · 없음
        with pytest.raises(BrainShapeError):
            lp.pick(db_session, card, actor=world["admin"], pick="other", to=bad, now=LATER)
        db_session.rollback()
    assert db_session.get(BrainChange, card).status == "open"


def test_pick_conflict_rolls_back_everything(world, monkeypatch):
    card = _link()

    def broken(*_args, **_kwargs):
        raise BrainTargetError("합성 — 연결을 넣다가 막힘")

    monkeypatch.setattr(lp, "propose_link", broken)
    with pytest.raises(BrainTargetError):
        lp.pick(db_session, card, actor=world["admin"], pick="both", to=SWING, now=LATER)
    db_session.rollback()
    db_session.expire_all()
    assert db_session.get(BrainChange, card).status == "open" and _live(RULE, SLIDE) is None and _live(RULE, SWING) is None


def test_pick_permission_admin_only_for_rules_bin(world):
    card = _link()
    with pytest.raises(BrainPermissionError):
        lp.pick(db_session, card, actor=world["cs"], pick="this", now=LATER)
    db_session.rollback()
    plain = propose_update(db_session, key=SLIDE, base_version=1, after={"text": "합성 옆으로 열려요"}, reason=REASON,
                           proposer=Proposer.user(world["admin"].id), now=NOW, known="")
    db_session.commit()
    with pytest.raises(BrainShapeError):  # ② 카드는 고르기가 아니다
        lp.pick(db_session, plain.id, actor=world["admin"], pick="this", now=LATER)


def test_rules_bin_not_in_admin_wide_bins(world):
    _link()
    assert "rules" not in ADMIN_WIDE_BINS and "rules" not in wide_bins(viewer_of(world["admin"]))
    assert ADMIN_WIDE_BINS == frozenset({"names", "mark", "calc"})  # ①④⑤ 는 표 그대로
    card = next(c for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"] if c["bin"] == "rules")
    assert card["main"]["bulk_ok"] is False


def test_bulk_apply_refuses_rule_link_and_recheck_cards(world):
    card = _link()
    recheck = recheck_card(db_session, world["measure"], "at_step", POLICY, STEP).id
    for ids in ([card], [recheck]):
        with pytest.raises(BrainShapeError):
            bulk_apply(db_session, ids, actor=world["admin"], now=LATER)
    assert db_session.get(BrainChange, card).status == "open" and db_session.get(BrainChange, recheck).status == "open"


def test_link_card_has_no_grade_b_confirm(world):
    card = _link()
    text_card = propose_update(db_session, key=RULE, base_version=1, after={"text": "합성 높이 추가비 새 글"}, reason=REASON,
                               proposer=Proposer.user(world["admin"].id), now=NOW, known="")
    db_session.commit()
    cards = {c["main"]["id"]: c for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"]}
    link_view = cards[card]["main"]
    assert link_view["grade"] == "B" and link_view["confirm"] is None and cards[card]["bin"] == "rules"
    assert cards[text_card.id]["main"]["confirm"] is not None  # 대조군 — ② 가격 규칙 글 고침은 확인 칸
    apply_decision(db_session, card, actor=world["admin"], base_version=None, now=LATER)  # 확인 값 없이 승인된다
    db_session.commit()
    assert _live(RULE, SLIDE) is not None


def test_reopen_undo_link_removes_added_link(world):
    card = _link()
    added = _pick(world, card, "other", to=SWING)["added"]
    reopen_decision(db_session, card, actor=world["admin"], undo_link=added, now=LATER)
    db_session.commit()
    db_session.expire_all()
    opened = db_session.get(BrainChange, card)
    assert opened.status == "open" and opened.decided_action is None and "decision" not in opened.gates
    assert _live(RULE, SWING) is None
    removed = db_session.scalars(select(BrainChange).where(BrainChange.op == "link_remove", BrainChange.link_to == SWING)).one()
    assert removed.status == "applied" and removed.decided_action == "reopen"


def test_night_step_does_not_repropose_picked_away_pair(world):
    card = _link()
    assert asked_before(db_session, "applies_to", RULE, SLIDE) == "open"
    _pick(world, card, "other", to=SWING)
    assert asked_before(db_session, "applies_to", RULE, SLIDE) == "refused_before"
    assert asked_before(db_session, "applies_to", RULE, HAUD_LINE) is None  # 대조군 — 다른 짝은 그대로
