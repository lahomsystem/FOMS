"""카드 다듬기 1단계 5 — 거절 까닭 한 줄(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 1단계 5 · 5절).

- 한 줄은 닫힌 제안의 ``gates.decision`` 에(감사 줄에는 ``noted`` 1 만 — 글 없음).
- 2 ~ 80자 · 줄바꿈 없음 · 가림 · 한자 관문. 비워도 받는다(옛 화면 — 칸이 없다).
- 방금 정한 것 되돌리기는 남긴 한 줄도 뺀다. 같은 제안 다시 막기는 한 줄이 있어도 그대로.
- ``gates`` 를 읽는 곳(카드 관문 줄 · 옮기기 ``fail`` 검사)은 ``decision`` 칸을 모른 척한다.
합성 계정 · 합성 지식 · 합성 글만(꾸민 전화번호 꼴 하나 — 가림 관문 시험).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.decide import reject_decision, reopen_decision
from foms.services.brain.display import GATE_LABELS
from foms.services.brain.errors import BrainGateError, BrainRejectedError, BrainShapeError
from foms.services.brain.gates import FAIL
from foms.services.brain.inbox import change_view
from foms.services.brain.proposals import Proposer, propose_update
from foms.services.brain.reject_notes import MAX_LINE, clean_line
from models import SecurityLog
from tests.support.brain_card_polish_support import LATER, SLIDE, polish_world
from tests.support.brain_support import NOW, REASON

NOTE = "합성 그 손님만 따로 부탁한 일이에요"


@pytest.fixture
def world(app):
    out = polish_world(db_session)
    db_session.commit()
    return out


def _content_card(admin, text: str = "합성 슬라이딩장은 문이 옆으로 열려요"):
    change = propose_update(db_session, key=SLIDE, base_version=1, after={"text": text}, reason=REASON,
                            proposer=Proposer.user(admin.id), now=NOW, known="")
    db_session.commit()
    return change


def _audit(change_id: int) -> dict:
    return db_session.execute(select(SecurityLog.detail).where(
        SecurityLog.action == "BRAIN_REJECT", SecurityLog.target_id == change_id)).scalar_one()


def test_reject_note_saved_in_gates_decision(world):
    card = _content_card(world["admin"])
    reject_decision(db_session, card.id, actor=world["admin"], code="one_customer", note=f"  {NOTE}  ", now=LATER)
    db_session.commit()
    db_session.expire_all()
    closed = db_session.get(BrainChange, card.id)
    assert closed.status == "rejected" and closed.reject_code == "one_customer"
    assert closed.gates["decision"] == {"pick": "reject", "note": NOTE}
    audit = _audit(card.id)
    assert audit["noted"] == 1 and audit["bin"] == "content" and NOTE not in str(audit)  # 감사 줄에는 글이 없다


def test_reject_note_mask_and_hanja_gate(world):
    card = _content_card(world["admin"])
    hanja = "합성 " + chr(0x5B57) + chr(0x5178) + " 까닭"
    for bad, failed in (("합성 연락처 010-1234-5678 로 받기", "mask"), (hanja, "hanja")):
        with pytest.raises(BrainGateError) as caught:
            reject_decision(db_session, card.id, actor=world["admin"], code="other", note=bad, now=LATER)
        assert failed in caught.value.failed
        db_session.rollback()
    assert db_session.get(BrainChange, card.id).status == "open"  # 걸리면 거절도 안 된다


def test_reject_note_one_line_2_to_80():
    assert clean_line("  합성   두 칸  ") == "합성 두 칸" and clean_line("가나") == "가나" and clean_line("가" * MAX_LINE)
    assert clean_line(None) is None and clean_line("   ") is None  # 빈 글은 없음
    for bad in ("가", "가" * (MAX_LINE + 1), "합성 첫 줄\n둘째 줄", 7):
        with pytest.raises(BrainShapeError):
            clean_line(bad)


def test_reject_without_note_still_accepted(world, app):
    card = _content_card(world["admin"])
    other = _content_card(world["admin"], "합성 다른 글로 바꿔요").id
    reject_decision(db_session, card.id, actor=world["admin"], code="wrong_number", now=LATER)
    db_session.commit()
    assert "decision" not in (db_session.get(BrainChange, card.id).gates or {}) and "noted" not in _audit(card.id)
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = world["admin"].id
    res = client.post(f"/api/brain/proposals/{other}/reject", json={"code": "not_policy"})  # 옛 화면 꼴 — 한 줄 없음
    assert res.status_code == 200 and res.get_json()["success"] is True
    res = client.post(f"/api/brain/proposals/{other}/reject", json={"code": "other", "note": "가"})
    assert res.status_code in (400, 409)  # 이미 닫힘(대조군 — 꼴 · 상태가 막는다)


def test_reopen_drops_decision_note(world):
    card = _content_card(world["admin"])
    reject_decision(db_session, card.id, actor=world["admin"], code="one_customer", note=NOTE, now=LATER)
    db_session.commit()
    reopen_decision(db_session, card.id, actor=world["admin"], now=LATER)
    db_session.commit()
    db_session.expire_all()
    opened = db_session.get(BrainChange, card.id)
    assert opened.status == "open" and "decision" not in (opened.gates or {}) and opened.gates.get("form") == "pass"


def test_rejected_before_still_blocks_same_proposal_with_note(world):
    card = _content_card(world["admin"])
    reject_decision(db_session, card.id, actor=world["admin"], code="one_customer", note=NOTE, now=LATER)
    db_session.commit()
    with pytest.raises(BrainRejectedError):
        _content_card(world["admin"])  # 같은 '후' 값 — 한 줄은 fields 가 아니라 gates 에 있어 견주기가 그대로다
    db_session.rollback()
    assert _content_card(world["admin"], "합성 다른 글").status == "open"  # 대조군 — 다른 글은 막히지 않는다


def test_gates_readers_ignore_decision_key(world):
    card = _content_card(world["admin"])
    gates = {**(card.gates or {}), "decision": {"pick": "reject", "note": NOTE}}
    card.gates = gates
    db_session.flush()
    view = change_view(card, None, {}, {})
    assert [g["name"] for g in view["gates"]] == [n for n in GATE_LABELS if n in gates] and "decision" not in GATE_LABELS
    assert [name for name, value in gates.items() if value == FAIL] == []  # 옮기기 fail 검사 꼴 — 객체는 'fail' 이 아니다
    db_session.rollback()
