"""연결 수명 — 연결 판 2 가 처음 생길 때 판 1 만 보던 곳(설계 글 ``docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`` 11절 위험 2).

- 판 되돌리기: 그대로 두기(기준 판 있는 링크 더하기)를 '더한 연결'로 보고 빼 버리지 않고 앞 판을 다시 더한다 · 닫기는 다시 더한다.
- 합치기 되돌리기: 옮긴 연결을 그 뒤 그대로 두기로 새 판으로 바꾸면 맞게 막는다(앞은 막히지 않음 — 대조군).
- 'AI 가 배운 것': 그대로 두기로 판이 바뀐 AI 연결은 '없음'이 아니라 '그 뒤 사람이 봄'(지우기 단추 없음).
합성 계정 · 합성 지식만(실제 지식 글 · 금액 · 손님 · 직원 이름 없음).
"""

from __future__ import annotations

import datetime

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain import apply as engine, learned, link_life, merge_apply
from foms.services.brain.decide import apply_decision
from foms.services.brain.errors import BrainTargetError
from foms.services.brain.link_life import recheck_rows
from foms.services.brain.rollback import rollback_release
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link
from tests.domains.test_brain_link_life import DOOR, RULE, SLIDE, auto_link, decide, edit, world  # noqa: F401 — world 픽스처
from tests.support.brain_merge_support import DOOR as MG_DOOR, KEEP, make_card, merge_world
from tests.support.brain_support import NOW, create

DAY2 = NOW + datetime.timedelta(days=1)


def _release(change_id):
    return db_session.get(BrainChange, change_id).release_no


def test_release_rollback_of_keep_restores_previous_version(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")  # 첫날 판
    decide(admin, "keep", when=DAY2)  # 다음 날 판 — 새 연결 판 2(실음 칸 확인 날)
    kept = current_link(db_session, "applies_to", RULE, DOOR)
    number = _release(kept.change_id)
    assert number != _release(db_session.execute(select(BrainChange.id).where(BrainChange.op == "update")).scalar())
    out = rollback_release(db_session, number, "common", actor=admin, confirm_number=number,
                           now=DAY2 + datetime.timedelta(minutes=5))
    db_session.commit()
    back = current_link(db_session, "applies_to", RULE, DOOR)
    assert back is not None and out["steps"] == 2  # 빼고 → 앞 판 값을 다시 더함(빼 버리지 않는다)
    assert (back.version, back.payload, back.human_approver_id) == (3, None, admin.id)


def test_release_rollback_of_close_readds(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    decide(admin, "close", when=DAY2)
    assert current_link(db_session, "applies_to", RULE, DOOR) is None
    number = db_session.execute(select(BrainChange.release_no).where(BrainChange.decided_action == "link_close")).scalar()
    rollback_release(db_session, number, "common", actor=admin, confirm_number=number,
                     now=DAY2 + datetime.timedelta(minutes=5))
    db_session.commit()
    assert current_link(db_session, "applies_to", RULE, DOOR).version == 2


def test_merge_undo_blocked_after_keep_on_moved_link(app, monkeypatch):
    world_ = merge_world(db_session)
    admin = world_["admin"]
    card = make_card(db_session)
    approved = NOW + datetime.timedelta(days=1)
    apply_decision(db_session, card.id, actor=admin, base_version=card.base_version, now=approved,
                   confirm={"field": "text", "value": card.fields["text"]["after"]})
    db_session.commit()
    monkeypatch.setattr(link_life, "TO_TEXT_SKIP", frozenset())  # 옮긴 '적용'의 끝 글 바뀜도 띄워서 그대로 두기를 누를 수 있게
    edit(admin, MG_DOOR, when=approved + datetime.timedelta(minutes=1), text="합성 여닫이 문짝 새 설명")
    moved = ("applies_to", KEEP, MG_DOOR)
    assert moved + ("to_text",) in [(r["kind"], r["from"], r["to"], r["reason"])
                                    for r in recheck_rows(db_session, viewer_of(admin), today=approved.date())]
    db_session.expire_all()
    card = db_session.get(BrainChange, card.id)
    merge_apply._untouched(db_session, card, merge_apply.children(db_session, card))  # 대조군: 아직 막히지 않음
    decide(admin, "keep", kind="applies_to", start=KEEP, end=MG_DOOR, when=approved + datetime.timedelta(minutes=2))
    with pytest.raises(BrainTargetError):
        merge_apply.undo_merge(db_session, card.id, actor=admin, now=approved + datetime.timedelta(minutes=3),
                               host=engine)
    assert current_link(db_session, *moved).version == 2  # 아무것도 안 바뀜


def test_learned_list_shows_seen_after_keep(world):
    admin = world["admin"]
    create(db_session, admin, "common/test-rule-b", item_type="build_rule", name="합성 둘째 규칙", text="합성 미닫이문은 바퀴로 연다")
    db_session.commit()
    auto_link(admin, "applies_to", "common/test-rule-b", SLIDE)
    change_id = current_link(db_session, "applies_to", "common/test-rule-b", SLIDE).change_id

    def state():
        row = next(r for r in learned.learned_list(db_session, viewer_of(admin))["items"] if r["id"] == change_id)
        return row["state"], row["can_undo"]

    assert state() == ("live", True)  # 대조군
    edit(admin, "common/test-rule-b", text="합성 옆으로 여는 문은 바퀴로 연다")
    decide(admin, "keep", start="common/test-rule-b", end=SLIDE)
    assert state() == ("changed", False)  # '없음'이 아니라 그 뒤 사람이 봄 — 지우기는 회사 지식 카드에서
    assert db_session.scalar(select(BrainLink.human_approver_id).where(
        BrainLink.from_key == "common/test-rule-b", BrainLink.superseded_at.is_(None))) == admin.id
