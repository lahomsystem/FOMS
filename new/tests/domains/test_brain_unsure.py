"""[모르겠음] — 카드를 닫지 않고 맨 뒤로 미뤄 두기(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` D363).

- 제안은 열린 채 · ``gates.decision == {"pick": "unsure"}`` · 감사 한 줄(같은 카드에 또 눌러도 한 번).
- 제안함 목록에서 미룬 카드는 맨 뒤, ``unsure: true``. 나중에 넣거나 거절하면 표시가 지워진다.
- 권한은 거절과 같다(결정 못 하는 사람 404 · 층 승인자는 자기 몫만) · 닫힌 카드는 막는다.
합성 계정 · 합성 지식만(네트워크 0).
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.decide import apply_decision, reject_decision
from foms.services.brain.errors import BrainPermissionError, BrainTargetError
from foms.services.brain.inbox import inbox
from foms.services.brain.scope import viewer_of
from foms.services.brain.unsure import mark_unsure
from models import SecurityLog
import foms.api.brain_review as brain_review_api
from tests.support.brain_review_support import review_world
from tests.support.brain_screen_support import TODAY
from tests.support.brain_support import NOW
from tests.support.client_helpers import client_for_user_id as _client


@pytest.fixture
def world(app, monkeypatch):
    monkeypatch.setattr(brain_review_api, "now_utc_naive", lambda: NOW)
    monkeypatch.setattr(brain_review_api, "get_today_kst", lambda: TODAY)
    return review_world(db_session)


def _row(change_id):
    db_session.expire_all()
    return db_session.get(BrainChange, change_id)


def _order(person):
    return [c["main"]["id"] for c in inbox(db_session, viewer_of(person), now=NOW)["cards"]]


def _audit(change_id):
    return db_session.scalars(select(SecurityLog).where(SecurityLog.action == "BRAIN_UNSURE",
                                                        SecurityLog.target_id == change_id)).all()


def test_unsure_keeps_the_proposal_open_with_a_marker_and_one_audit_row(world):
    admin, card = world["people"]["admin"], world["changes"]["price"]
    out = mark_unsure(db_session, card, actor=admin, view_ms=1500, now=NOW)
    db_session.commit()
    assert out == {"change_id": card, "unsure": True}
    row = _row(card)
    assert row.status == "open" and row.decided_by is None and row.gates["decision"] == {"pick": "unsure"}
    assert len(_audit(card)) == 1 and _audit(card)[0].user_id == admin.id
    mark_unsure(db_session, card, actor=admin, view_ms=900, now=NOW)  # 또 눌러도 감사 줄은 한 번
    db_session.commit()
    assert len(_audit(card)) == 1 and _row(card).gates["decision"] == {"pick": "unsure"}


def test_unsure_card_goes_last_with_the_flag(world):
    admin, ch = world["people"]["admin"], world["changes"]
    before = _order(admin)
    assert ch["price"] in before and len(before) >= 3
    mark_unsure(db_session, before[0], actor=admin, now=NOW)
    db_session.commit()
    cards = inbox(db_session, viewer_of(admin), now=NOW)["cards"]
    ids = [c["main"]["id"] for c in cards]
    assert ids == before[1:] + [before[0]]  # 나머지 차례는 그대로, 미룬 카드만 맨 뒤
    assert [bool(c["unsure"]) for c in cards] == [False] * (len(cards) - 1) + [True]
    assert all("ask" in c and c["ask"]["unsure"] is True for c in cards)


def test_two_unsure_cards_keep_their_own_order_at_the_end(world):
    admin = world["people"]["admin"]
    before = _order(admin)
    for card in (before[0], before[1]):
        mark_unsure(db_session, card, actor=admin, now=NOW)
    db_session.commit()
    assert _order(admin) == before[2:] + [before[0], before[1]]


def test_marker_is_cleared_when_the_card_is_applied_or_rejected_later(world):
    admin, ch = world["people"]["admin"], world["changes"]
    for card in (ch["cs"], ch["drawing"]):
        mark_unsure(db_session, card, actor=admin, now=NOW)
    db_session.commit()
    apply_decision(db_session, ch["cs"], actor=admin, base_version=1, now=NOW)
    reject_decision(db_session, ch["drawing"], actor=admin, code="other", now=NOW)
    db_session.commit()
    assert "decision" not in (_row(ch["cs"]).gates or {}) and _row(ch["cs"]).status == "applied"
    assert "decision" not in (_row(ch["drawing"]).gates or {}) and _row(ch["drawing"]).status == "rejected"


def test_reject_with_a_reason_note_keeps_the_note_and_drops_the_marker(world):
    admin, card = world["people"]["admin"], world["changes"]["cs"]
    mark_unsure(db_session, card, actor=admin, now=NOW)
    reject_decision(db_session, card, actor=admin, code="other", note="이름이 맞지 않습니다", now=NOW)
    db_session.commit()
    row = _row(card)
    assert row.status == "rejected" and row.gates["decision"]["note"] == "이름이 맞지 않습니다"
    assert row.gates["decision"]["pick"] != "unsure"


def test_closed_card_cannot_be_marked(world):
    admin, card = world["people"]["admin"], world["changes"]["cs"]
    reject_decision(db_session, card, actor=admin, code="other", now=NOW)
    db_session.commit()
    with pytest.raises(BrainTargetError):
        mark_unsure(db_session, card, actor=admin, now=NOW)
    db_session.rollback()
    assert "decision" not in (_row(card).gates or {}) and not _audit(card)


def test_permission_is_the_same_as_reject(world):
    people, ch = world["people"], world["changes"]
    for name in ("sales_mgr", "cs_staff", "viewer"):  # 결정 못 하는 사람
        with pytest.raises(BrainPermissionError):
            mark_unsure(db_session, ch["cs"], actor=people[name], now=NOW)
        db_session.rollback()
    with pytest.raises(BrainPermissionError):  # 층 승인자도 자기가 볼 수 없는 제안은 못 건드린다
        mark_unsure(db_session, ch["hidden"], actor=people["cs_mgr"], now=NOW)
    db_session.rollback()
    mark_unsure(db_session, ch["cs"], actor=people["cs_mgr"], now=NOW)  # 자기 몫은 된다
    db_session.commit()
    assert _row(ch["cs"]).gates["decision"] == {"pick": "unsure"}
    assert _row(ch["hidden"]).gates in (None, {}) or "decision" not in _row(ch["hidden"]).gates


@pytest.mark.parametrize("name", ["sales_mgr", "cs_staff", "viewer"])
def test_route_gives_404_to_people_who_cannot_decide(app, world, name):
    ids = {n: u.id for n, u in world["people"].items()}
    resp = _client(app, ids[name]).post(f"/api/brain/proposals/{world['changes']['cs']}/unsure", json={})
    assert resp.status_code == 404 and resp.get_json() == {"success": False, "data": None, "error": "찾을 수 없습니다."}
    assert "decision" not in (_row(world["changes"]["cs"]).gates or {})


def test_route_marks_for_admin_and_approver_and_hides_what_they_may_not_see(app, world):
    ids, ch = {n: u.id for n, u in world["people"].items()}, world["changes"]
    admin = _client(app, ids["admin"]).post(f"/api/brain/proposals/{ch['price']}/unsure", json={"view_ms": 700})
    body = admin.get_json()
    assert admin.status_code == 200 and body["success"] is True and body["error"] is None
    assert body["data"] == {"change_id": ch["price"], "unsure": True, "message": "맨 뒤로 미뤄 두었습니다."}
    assert _row(ch["price"]).status == "open" and _row(ch["price"]).gates["decision"] == {"pick": "unsure"}
    cs = _client(app, ids["cs_mgr"])
    assert cs.post(f"/api/brain/proposals/{ch['cs']}/unsure", json={}).status_code == 200
    hidden = cs.post(f"/api/brain/proposals/{ch['hidden']}/unsure", json={})
    missing = cs.post("/api/brain/proposals/999999/unsure", json={})
    assert hidden.status_code == missing.status_code == 404 and hidden.get_json() == missing.get_json()  # 있는지도 알리지 않는다
    listing = _client(app, ids["admin"]).get("/api/brain/inbox").get_json()["data"]["cards"]
    assert {c["main"]["id"] for c in listing[-2:]} == {ch["price"], ch["cs"]} and all(c["unsure"] for c in listing[-2:])
    assert not any(c["unsure"] for c in listing[:-2])
    closed = _client(app, ids["admin"]).post(f"/api/brain/proposals/{ch['cs']}/reject", json={"code": "other", "note": "이름이 맞지 않습니다"})
    assert closed.status_code == 200 and _row(ch["cs"]).gates["decision"]["note"] == "이름이 맞지 않습니다"
    again = _client(app, ids["admin"]).post(f"/api/brain/proposals/{ch['cs']}/unsure", json={})
    assert again.status_code in (404, 409)  # 닫힌 카드는 막힌다
