"""연결 수명 단계 5 — 지우기(설계 글 ``docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`` 4절 단계 5 — 운영 0건이라 작게).

- 지우기 카드의 '승인의 뜻'에 함께 닫힐 연결 수 한 줄(사람이 이은 것 따로) · 닿은 연결이 없으면 그대로(대조군).
- 지우기 감사 줄에 닫은 연결 수 · 사람이 이은 수(수만).
- 'AI 가 배운 것' 지우기 · 문장으로 고치기 되돌리기가 새로 만든 지식을 지울 때 사람이 이은 연결이 닿아 있으면 막는다(AI 연결만이면 지움).
- 지운 지식은 판 되돌리기로 돌아오고 그 지우기가 닫은 연결도 다시 더해진다. 항목 되돌리기 단추는 지금 판이 없는 지식을 열지 않는다.
합성 계정 · 합성 지식만(실제 지식 글 · 금액 · 손님 · 직원 이름 없음).
"""

from __future__ import annotations

import datetime

import pytest
from sqlalchemy import select

from db import db_session
from foms.services.brain import learned
from foms.services.brain.action_runner import perform
from foms.services.brain.actions import FAILURES
from foms.services.brain.apply import AutoLearn, apply_change
from foms.services.brain.change_request_apply import _revert_item
from foms.services.brain.change_request_check import STATE_REVERT_BLOCKED, STATE_REVERTED
from foms.services.brain.errors import BrainHumanLinkError, BrainPermissionError
from foms.services.brain.inbox import inbox
from foms.services.brain.proposals import Proposer, propose_create, propose_delete
from foms.services.brain.rollback import rollback_release
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link, current_object
from models import SecurityLog
from tests.domains.test_brain_link_life import DOOR, LATER, RULE, SLIDE, auto_link, world  # noqa: F401 — world 픽스처
from tests.support.brain_support import NOW, REASON, agent_judge, create, link

LINE = "승인하면 이 지식에 걸린 연결 2건도 함께 해제됩니다. 그중 사람이 승인한 연결은 1건입니다."


def _delete(admin, key, when=LATER):
    made = propose_delete(db_session, key=key, base_version=current_object(db_session, key).version, reason=REASON,
                          proposer=Proposer.user(admin.id), now=when)
    db_session.commit()
    return made


def _ai_item(admin, key, when=NOW):
    with agent_judge():
        made = propose_create(db_session, key=key, brand="LAHOM", layer="cs", item_type="situation",
                              values={"name": "합성 배운 상황", "text": "합성 배운 상황 글", "status": "active",
                                      "visibility": "all", "evidence_kind": "case"},
                              reason="합성", proposer=Proposer.agent_named("cs_handoff_learning"),
                              evidence=["case:1", "case:2"], now=when, known="")
    apply_change(db_session, made.id, actor=None, now=when, auto=AutoLearn(admin.id))
    db_session.commit()
    return made


@pytest.fixture
def two_links(world):
    """제작 조건 하나에 연결 둘 — 사람이 이은 것(제품) · AI 가 바로 넣은 것(다른 제품)."""
    auto_link(world["admin"], "applies_to", RULE, SLIDE)
    return world


def test_delete_card_line_counts_links(two_links):
    admin = two_links["admin"]
    made = _delete(admin, RULE)
    create(db_session, admin, "common/test-lone", name="합성 외톨이 문")
    lone = _delete(admin, "common/test-lone")
    views = {card["main"]["id"]: card["main"] for card in inbox(db_session, viewer_of(admin), now=LATER)["cards"]}
    assert LINE in views[made.id]["meaning"]
    assert "걸린 연결" not in views[lone.id]["meaning"]  # 대조군: 닿은 연결이 없으면 줄이 없다


def test_delete_audit_counts(two_links):
    admin = two_links["admin"]
    made = _delete(admin, RULE)
    apply_change(db_session, made.id, actor=admin, now=LATER)
    db_session.commit()
    detail = db_session.execute(select(SecurityLog.detail).where(SecurityLog.target_id == made.id,
                                                                 SecurityLog.action == "BRAIN_APPLY")).scalar_one()
    assert (detail["links_closed"], detail["human_links_closed"]) == (2, 1)
    assert current_link(db_session, "applies_to", RULE, DOOR) is None and current_link(db_session, "applies_to", RULE, SLIDE) is None


def test_learned_undo_blocked_by_human_link(world):
    admin = world["admin"]
    made = _ai_item(admin, "lahom/test-learned")
    other = _ai_item(admin, "lahom/test-learned-b")
    auto_link(admin, "applies_to", "lahom/test-learned-b", DOOR)  # AI 연결만 — 지우기가 함께 닫아도 된다(대조군)
    link(db_session, admin, "applies_to", "lahom/test-learned", DOOR)  # 사람이 이은 연결
    db_session.commit()
    with pytest.raises(BrainHumanLinkError):
        learned.undo(db_session, made.id, actor=admin, now=LATER)
    db_session.rollback()
    assert current_object(db_session, "lahom/test-learned") is not None
    _action, out = perform(db_session, "learned_undo", actor=admin, body={"change_id": other.id}, now=LATER)
    db_session.commit()
    assert current_object(db_session, "lahom/test-learned-b") is None and "삭제했습니다" in out["message"]
    assert FAILURES[BrainHumanLinkError.code] == "사람이 승인한 연결이 걸려 있어 삭제할 수 없습니다. 이 지식의 상세 화면에서 사용 중지를 제안해 주세요."


def test_change_request_undo_blocked_by_human_link(world):
    admin = world["admin"]
    ids = {}
    for key in ("common/test-made", "common/test-made-b"):
        made = propose_create(db_session, key=key, brand="COMMON", layer="common", item_type="build_rule",
                              values={"name": "합성 만든 규칙", "text": "합성 만든 규칙 글", "status": "active",
                                      "visibility": "all"}, reason=REASON, proposer=Proposer.user(admin.id), now=NOW,
                              known="")
        apply_change(db_session, made.id, actor=admin, now=NOW)
        ids[key] = made.id
    link(db_session, world["other"], "applies_to", "common/test-made", DOOR)
    db_session.commit()
    ctx = {"reason": "합성 되돌리기", "proposer": Proposer.user(admin.id), "now": LATER, "request_id": None}
    blocked, plain = {"change_id": ids["common/test-made"]}, {"change_id": ids["common/test-made-b"]}
    _revert_item(db_session, admin, blocked, ctx)
    _revert_item(db_session, admin, plain, ctx)
    db_session.commit()
    assert (blocked["state"], blocked["check"]) == (STATE_REVERT_BLOCKED, {
        "code": "BRAIN_HUMAN_LINK", "text": "사람이 승인한 연결이 걸려 있어 삭제할 수 없습니다. 이 지식의 상세 화면에서 사용 중지를 제안해 주세요."})
    assert current_object(db_session, "common/test-made") is not None
    assert plain["state"] == STATE_REVERTED and current_object(db_session, "common/test-made-b") is None  # 대조군


def test_deleted_item_comes_back_with_its_links_by_release_rollback(two_links):
    """설계 글은 '항목 되돌리기로 지운 지식을 다시 만들면'이라 했지만 그 단추(``item_rollback``)는 지금 판이 없는 지식을 열지 않는다
    (볼 수 없는 것과 같은 404) — 지운 지식이 돌아오는 길은 판 되돌리기뿐이고, 그 길은 지우기가 닫은 연결을 다시 더한다."""
    admin = two_links["admin"]
    when = NOW + datetime.timedelta(days=1)
    made = _delete(admin, RULE, when=when)
    apply_change(db_session, made.id, actor=admin, now=when)
    db_session.commit()
    with pytest.raises(BrainPermissionError):
        perform(db_session, "item_rollback", actor=admin, now=when,
                body={"key": RULE, "to_version": 1, "reason": REASON})
    db_session.rollback()
    number = db_session.get(type(made), made.id).release_no
    rollback_release(db_session, number, "common", actor=admin, confirm_number=number,
                     now=when + datetime.timedelta(minutes=5))
    db_session.commit()
    assert current_object(db_session, RULE) is not None
    assert current_link(db_session, "applies_to", RULE, DOOR) is not None
    assert current_link(db_session, "applies_to", RULE, SLIDE) is not None
