"""제안함 묶음 승인 되돌리기(설계 글 docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md 일 3 '묶음') — 서비스 · API.

- 묶음으로 승인한 줄만 연결을 빼고 다시 연다. 틀림 표시로 거절한 줄은 그대로(거절은 ``reopen`` 몫).
- 줄마다 저장점 — 한 줄이 막혀도(그 뒤에 연결이 바뀜) 나머지는 되돌리고, 막힌 줄은 오류 코드와 함께 돌려준다.
- 승인한 사람이나 사장님만 · 하루 안에서만. 다시 열린 줄은 다시 승인할 수 있다.
합성 계정 · 합성 지식만(네트워크 0). 묶음 만들기 도구는 ``test_brain_lanes`` 것을 쓴다.
"""

from __future__ import annotations

import datetime

import pytest
from sqlalchemy import select

from db import db_session
from foms.services.brain.apply import apply_change
from foms.services.brain.decide import REOPEN_WINDOW
from foms.services.brain.errors import BrainPermissionError, BrainShapeError, BrainTargetError
from foms.services.brain.group_decide import decide_group
from foms.services.brain.group_undo import UNDO_ACTION, undo_group
from foms.services.brain.proposals import Proposer, propose_link
from foms.services.brain.store import current_link
from models import SecurityLog
from tests.domains.test_brain_lanes import LATER, WIDE, _links, _row, world  # noqa: F401 — world 는 fixture
from tests.support.client_helpers import client_for_user_id as _client

SOON = LATER + datetime.timedelta(minutes=1)


@pytest.fixture
def decided(world):
    """묶음 넷을 승인했다(둘째 줄은 틀림 표시로 거절) — 승인 셋 · 거절 하나."""
    ids = _links("applies_to", world["facts"][:4], WIDE)
    wrong = ids[1]
    out = decide_group(db_session, world["admin"], ids, [wrong], 4000, now=LATER)
    db_session.commit()
    assert [a["id"] for a in out["applied"]] == [i for i in ids if i != wrong] and out["rejected"] == [{"id": wrong, "code": "other"}]
    return {**world, "ids": ids, "wrong": wrong, "approved": [i for i in ids if i != wrong], "gid": out["group"]}


def _link_of(change_id):
    db_session.expire_all()
    row = _row(change_id)
    return current_link(db_session, row.link_kind, row.link_from, row.link_to)


def test_undo_takes_back_only_the_approved_lines_and_reopens_them(decided):
    assert all(_link_of(i) is not None for i in decided["approved"])
    out = undo_group(db_session, decided["admin"], decided["gid"], now=SOON)
    db_session.commit()
    assert out["group"] == decided["gid"] and out["blocked"] == [] and out["count"] == 3
    assert [u["id"] for u in out["undone"]] == decided["approved"]
    for change_id in decided["approved"]:
        row = _row(change_id)
        assert (row.status, row.decided_by, row.decided_at, row.decided_action, row.result_version, row.release_no) == (
            "open", None, None, None, None, None)
        assert _link_of(change_id) is None  # 넣었던 연결을 도로 뺐다
    gone = _row(decided["wrong"])  # 대조군 — 거절한 줄은 건드리지 않는다
    assert (gone.status, gone.reject_code, gone.decided_action) == ("rejected", "other", "reject")
    logs = db_session.scalars(select(SecurityLog).where(SecurityLog.action == "BRAIN_GROUP_UNDO")).all()
    assert sorted(log.target_id for log in logs) == decided["approved"] and all(log.detail["group"] == decided["gid"] for log in logs)
    removed = _row(out["undone"][0]["removed_by"])  # 뺀 길은 연결 빼기 제안 → 반영 동작
    assert (removed.op, removed.status, removed.decided_action) == ("link_remove", "applied", UNDO_ACTION)


def test_reopened_lines_can_be_approved_again(decided):
    undo_group(db_session, decided["admin"], decided["gid"], now=SOON)
    db_session.commit()
    again = decide_group(db_session, decided["admin"], decided["approved"], [], 3000, now=SOON + datetime.timedelta(minutes=1))
    db_session.commit()
    assert again["failed"] == [] and [a["id"] for a in again["applied"]] == decided["approved"]
    assert all(_link_of(i) is not None for i in decided["approved"])


def test_a_blocked_line_does_not_stop_the_others_and_comes_back_with_its_reason(decided):
    blocked_id = decided["approved"][0]
    row = _row(blocked_id)
    link = current_link(db_session, row.link_kind, row.link_from, row.link_to)
    later = propose_link(db_session, op="link_remove", kind=row.link_kind, from_key=row.link_from, to_key=row.link_to,
                         base_version=link.version, reason="합성 — 승인 뒤에 다른 사람이 뺌", proposer=Proposer.user(decided["admin"].id),
                         now=LATER)
    apply_change(db_session, later.id, actor=decided["admin"], now=LATER)  # 그 뒤에 연결이 또 바뀌었다
    db_session.commit()
    out = undo_group(db_session, decided["admin"], decided["gid"], now=SOON)
    db_session.commit()
    assert out["blocked"] == [{"id": blocked_id, "code": "BRAIN_TARGET"}]
    assert [u["id"] for u in out["undone"]] == decided["approved"][1:]
    assert _row(blocked_id).status == "applied"  # 막힌 줄은 그대로(반쯤 되돌리지 않는다)
    assert all(_row(i).status == "open" for i in decided["approved"][1:])


@pytest.mark.parametrize("name", ["sales_mgr", "cs_mgr", "cs_staff", "viewer"])
def test_somebody_who_did_not_decide_the_group_is_denied(decided, name):
    with pytest.raises(BrainPermissionError):
        undo_group(db_session, decided["people"][name], decided["gid"], now=SOON)
    assert all(_row(i).status == "applied" and _link_of(i) is not None for i in decided["approved"])


def test_only_inside_the_window_and_only_for_known_groups(decided):
    with pytest.raises(BrainTargetError):
        undo_group(db_session, decided["admin"], decided["gid"], now=LATER + REOPEN_WINDOW + datetime.timedelta(minutes=1))
    with pytest.raises(BrainTargetError):
        undo_group(db_session, decided["admin"], "g-nothingthere", now=SOON)
    for bad in (None, "", 7, "x" * 65):
        with pytest.raises(BrainShapeError):
            undo_group(db_session, decided["admin"], bad, now=SOON)
    assert all(_row(i).status == "applied" for i in decided["approved"])


def test_a_second_undo_blocks_every_line_and_writes_nothing(decided):
    undo_group(db_session, decided["admin"], decided["gid"], now=SOON)
    db_session.commit()
    out = undo_group(db_session, decided["admin"], decided["gid"], now=SOON)
    assert out["undone"] == [] and out["count"] == len(decided["approved"])
    assert [b["id"] for b in out["blocked"]] == decided["approved"]
    assert {b["code"] for b in out["blocked"]} == {"BRAIN_TARGET"}


# ── API ───────────────────────────────────────────────────────────────────
def _post(app, uid, path, body):
    return _client(app, uid).post(f"/api/brain/proposals/{path}", json=body)


def test_route_undoes_a_group_approved_through_the_route(app, world):
    ids = _links("applies_to", world["facts"][:4], WIDE)
    uid = world["uid"]["admin"]
    made = _post(app, uid, "group", {"ids": ids, "wrong": [ids[0]], "seen_ms": 4000}).get_json()["data"]
    resp = _post(app, uid, "group/undo", {"group": made["group"]})
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    assert [u["id"] for u in body["data"]["undone"]] == ids[1:] and body["data"]["blocked"] == []
    assert body["data"]["message"] == "3건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요."
    assert all(_row(i).status == "open" for i in ids[1:]) and _row(ids[0]).status == "rejected"
    again = _post(app, uid, "group/undo", {"group": made["group"]}).get_json()["data"]  # 두 번째 — 막힌 줄만
    assert again["undone"] == [] and len(again["blocked"]) == 3 and "되돌릴 수 있는 줄이 없습니다." in again["message"]


def test_route_gives_404_to_others_and_400_to_a_bad_body(app, world):
    ids = _links("applies_to", world["facts"][:4], WIDE)
    made = _post(app, world["uid"]["admin"], "group", {"ids": ids}).get_json()["data"]
    for name in ("sales_mgr", "cs_staff", "viewer"):
        resp = _post(app, world["uid"][name], "group/undo", {"group": made["group"]})
        assert resp.status_code == 404 and resp.get_json() == {"success": False, "data": None, "error": "찾을 수 없습니다."}
    assert _post(app, world["uid"]["admin"], "group/undo", {}).status_code == 400
    assert all(_row(i).status == "applied" for i in ids)
