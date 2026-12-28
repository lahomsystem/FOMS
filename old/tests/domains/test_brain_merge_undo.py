"""합치기 되돌리기(설계 글 ``docs/specs/2026-11-29-brain-merge-card_SPEC.md`` 6절 · 8절) — 한 묶음으로 앞 모습.

- 되돌리기 한 번에 은퇴한 지식 · 남길 지식이 앞 판 값으로, 더한 연결은 빠지고 뺀 연결은 다시 생긴다(카드 줄 ``merge_undone``).
- 그 뒤에 또 바뀐 지식이 있으면 통째로 막는다(아무것도 안 써짐) · 사장님(ADMIN) 밖은 거절(API 는 없는 것과 같은 404).
- 판 되돌리기(그 판 · 층)로도 합치기가 같이 풀린다.
합성 계정 · 합성 지식만(손님 글 · 직원 이름 · 금액 · 회사 지식 글 없음 · 네트워크 0).
"""

from __future__ import annotations

import datetime

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain import apply as engine
from foms.services.brain.apply import apply_change
from foms.services.brain.decide import apply_decision
from foms.services.brain.errors import BrainPermissionError, BrainTargetError
from foms.services.brain.merge_apply import UNDONE, undo_merge
from foms.services.brain.proposals import Proposer, propose_update
from foms.services.brain.rollback import rollback_release
from foms.services.brain.store import current_link, current_object
from models import SecurityLog
from tests.support.brain_merge_support import DROPPED, KEEP, KEEP_TEXT, MOVED, RETIRE, STAYED, make_card, merge_world
from tests.support.brain_support import NOW, REASON

#: 합치기 승인은 지식을 만든 다음 날(하루 판이 따로 — 판 되돌리기가 그 판만 되돌리게), 되돌리기는 그 뒤.
APPROVED_AT = NOW + datetime.timedelta(days=1)
UNDO_AT = APPROVED_AT + datetime.timedelta(minutes=5)


@pytest.fixture
def merged(app):
    """합친 뒤(커밋함) — ``{"people", "admin", "card"}``."""
    world = merge_world(db_session)
    card = make_card(db_session)
    apply_decision(db_session, card.id, actor=world["admin"], base_version=card.base_version, now=APPROVED_AT,
                   confirm={"field": "text", "value": card.fields["text"]["after"]})
    db_session.commit()
    db_session.expire_all()
    return {**world, "card": db_session.get(BrainChange, card.id)}


def _live(ident):
    return current_link(db_session, *ident) is not None


def _counts():
    return tuple(db_session.scalar(select(func.count()).select_from(m)) for m in (BrainObject, BrainLink, BrainChange))


def test_one_undo_brings_everything_back(merged):
    admin, card = merged["admin"], merged["card"]
    out = undo_merge(db_session, card.id, actor=admin, now=UNDO_AT, host=engine)
    db_session.commit()
    keep = current_object(db_session, KEEP)
    assert (keep.text, "aliases" in (keep.payload or {}), keep.checked_at) == (KEEP_TEXT, False, None)
    assert {current_object(db_session, key).status for key in RETIRE} == {"active"}
    for old, new in MOVED.items():
        assert _live(old) and not _live(new), old
    assert all(_live(old) for old in DROPPED) and all(_live(old) for old in STAYED)
    db_session.expire_all()
    assert db_session.get(BrainChange, card.id).decided_action == UNDONE
    assert out["steps"] == 2 + 4 + 3 + 1  # 더한 연결 빼기 · 뺀 연결 다시 더하기 · 은퇴 셋 · 남길 지식
    assert db_session.scalar(select(SecurityLog.target_id).where(SecurityLog.action == "BRAIN_MERGE_UNDO")) == card.id
    with pytest.raises(BrainTargetError):  # 두 번 되돌리지 않는다
        undo_merge(db_session, card.id, actor=admin, now=UNDO_AT, host=engine)


def test_a_later_change_blocks_the_whole_undo(merged):
    admin, card = merged["admin"], merged["card"]
    keep = current_object(db_session, KEEP)
    edit = propose_update(db_session, key=KEEP, base_version=keep.version, after={"name": "합성 문 높이 사람이 고침"},
                          reason=REASON, proposer=Proposer.user(admin.id), now=UNDO_AT, known="")
    apply_change(db_session, edit.id, actor=admin, now=UNDO_AT)
    db_session.commit()
    before = _counts()
    with pytest.raises(BrainTargetError):
        undo_merge(db_session, card.id, actor=admin, now=UNDO_AT, host=engine)
    db_session.rollback()
    assert _counts() == before and {current_object(db_session, key).status for key in RETIRE} == {"retired"}


def test_only_the_owner_undoes_and_the_api_answers_in_the_usual_shape(merged, app):
    card_id = merged["card"].id
    with pytest.raises(BrainPermissionError):
        undo_merge(db_session, card_id, actor=merged["people"]["cs_mgr"], now=UNDO_AT, host=engine)
    db_session.rollback()
    clients = {}
    for name in ("cs_mgr", "admin"):
        clients[name] = app.test_client()
        with clients[name].session_transaction() as sess:
            sess["user_id"] = merged["people"][name].id
    denied = clients["cs_mgr"].post(f"/api/brain/proposals/{card_id}/merge-undo", json={})
    assert denied.status_code == 404 and denied.get_json()["error"] == "찾을 수 없습니다."
    done = clients["admin"].post(f"/api/brain/proposals/{card_id}/merge-undo", json={})
    assert done.status_code == 200 and done.get_json()["success"]
    assert done.get_json()["data"]["message"].startswith("합치기를 되돌렸습니다")
    again = clients["admin"].post(f"/api/brain/proposals/{card_id}/merge-undo", json={})
    assert again.status_code == 409 and again.get_json()["data"]["code"] == "BRAIN_TARGET"
    db_session.expire_all()
    assert current_object(db_session, KEEP).text == KEEP_TEXT


def test_a_release_rollback_also_undoes_the_merge(merged):
    admin, card = merged["admin"], merged["card"]
    rollback_release(db_session, card.release_no, "common", actor=admin, confirm_number=card.release_no, now=UNDO_AT)
    db_session.commit()
    assert current_object(db_session, KEEP).text == KEEP_TEXT
    assert {current_object(db_session, key).status for key in RETIRE} == {"active"}
    assert all(_live(old) for old in MOVED) and not any(_live(new) for new in MOVED.values())
    assert all(_live(old) for old in DROPPED)
