"""시공팀 'AS 처리 완료' — POST·PATCH /api/orders/<id>/as/installer-done 와 .../cancel, 그리고 열린 AS 다시 접수 막기.

고정하는 것(설계서 as-complete-mock/SPEC.md §3.2 · §3.3 · §6 A):
- 완료: 상태 · 완료일(KST 오늘) · 완료 글 한 줄 · 건 표시, 'AS 완료' 시스템 줄 없음, AS방 알림 없음, 빈 글 · 501자 400, 두 번째 409.
- 고치기 · 취소: 쓴 날 안에 쓴 본인(또는 사무)만. 날이 지났거나 남이 쓴 글이거나 사무실이 끝낸 건이면 403 + 아무것도 안 바뀜.
- 완료 글은 ``POST /as/log`` 로 못 만든다. 사무실 재개봉이 건 표시를 걷는다.
- 시공팀이 열린 AS 에 다시 접수하면 409 + 아무것도 안 바뀜(닫기 같은 부수 효과도 없음). 사무실 재접수 · 새 건 접수는 그대로.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import copy
from unittest import mock

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.erp_display import get_today_kst
from models import User
from tests.domains.test_as_cancel import _login, _order, _register, _reload
from tests.support.as_installer_paths import INSTALLER_DONE_KEY, patch_target
from tests.support.as_visits_paths import cycle_status
from tests.support.as_visits_paths import patch_target as register_patch_target

NOTE = "가짜 경첩을 갈아 끼움"
URL = "/api/orders/{}/as/installer-done"


def _sd(oid: int) -> dict:
    return _reload(oid).structured_data


def _cycle(oid: int) -> dict:
    return list((_sd(oid).get("as_lifecycle") or {}).get("cycles") or [])[-1]


def _log(oid: int) -> list[dict]:
    return list((_sd(oid).get("shipment") or {}).get("as_log") or [])


def _completions(oid: int, *, hidden: bool = False) -> list[dict]:
    return [e for e in _log(oid) if e.get("type") == "completion" and (hidden or e.get("deleted") is not True)]


def _done(client, oid: int, note=NOTE):
    return client.post(URL.format(oid), json={"note": note})


def _patch(client, oid: int, note="고친 가짜 내용"):
    return client.patch(URL.format(oid), json={"note": note})


def _cancel(client, oid: int):
    return client.post(URL.format(oid) + "/cancel", json={})


def _today() -> str:
    return get_today_kst().strftime("%Y-%m-%d")


def _snapshot(oid: int) -> tuple:
    order = _reload(oid)
    return (order.status, order.as_completed_date, copy.deepcopy(order.structured_data))


def _open_as(client) -> int:
    """사무실이 접수한 열린 AS(접수 상태) 하나."""
    _login(client)  # CS 팀 사무실
    oid = _order(stage="COMPLETED")
    _register(client, oid, "가짜 문짝 처짐")
    return oid


def _assign(oid: int, *names: str) -> None:
    """이 AS 에 갈 기사를 시공자 칸에 적는다 — 시공팀은 담당 기사만 끝낼 수 있다(사장님 2026-12-23)."""
    order = _reload(oid)
    sd = copy.deepcopy(order.structured_data)
    sd.setdefault("shipment", {})["construction_workers"] = list(names)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _login_assigned(client, oid: int):
    """시공팀 사람으로 로그인하고 그 사람을 이 AS 기사로 정한다."""
    user = _login(client, role="STAFF", team="CONSTRUCTION")
    user_id, name = user.id, user.name
    _assign(oid, name)
    return db_session.get(User, user_id)


def _installer_done(client, *, note: str = NOTE):
    """시공팀 사람이 열린 AS 를 직접 끝낸다. (주문 번호, 그 사람)."""
    oid = _open_as(client)
    user = _login_assigned(client, oid)
    resp = _done(client, oid, note)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return oid, user


def _set_completed_date(oid: int, value: str) -> None:
    order = _reload(oid)
    sd = copy.deepcopy(order.structured_data)
    sd["as_lifecycle"]["cycles"][-1]["completed_date"] = value
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _office_finish(client, oid: int) -> None:
    start = client.post(f"/api/orders/{oid}/as/start", json={"reason": "방문", "description": "가짜 수리"})
    assert start.status_code == 200, start.get_data(as_text=True)
    done = client.post(f"/api/orders/{oid}/as/complete", json={"note": "사무실에서 끝냄"})
    assert done.status_code == 200, done.get_data(as_text=True)


# ── 완료 ────────────────────────────────────────────────────────────────────

def test_installer_done_completes_the_case_and_leaves_one_line(client) -> None:
    oid = _open_as(client)
    user = _login_assigned(client, oid)
    with mock.patch("foms.api.cs.as_construction_push.run_manual_push") as pushed:
        resp = _done(client, oid)
        body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    cycle = _cycle(oid)
    lines = _completions(oid)
    assert len(lines) == 1 and lines[0]["text"] == NOTE and lines[0]["by_id"] == user.id
    assert body["data"] == {"log_id": lines[0]["id"], "completed_date": _today(), "by": user.name}
    assert cycle_status(cycle) == "COMPLETED" and cycle["completed_date"] == _today()
    assert cycle[INSTALLER_DONE_KEY] == lines[0]["id"]
    assert _reload(oid).as_completed_date == _today()
    # 따로 'AS 완료' 시스템 줄을 남기지 않고, AS방에도 알리지 않는다.
    assert [e for e in _log(oid) if e.get("type") == "system" and str(e.get("text")) == "AS 완료"] == []
    pushed.assert_not_called()


def test_installer_done_rejects_blank_and_too_long_note(client) -> None:
    oid = _open_as(client)
    _login_assigned(client, oid)
    before = _snapshot(oid)
    for note in ("", "   ", None):
        resp = _done(client, oid, note)
        body = resp.get_json()
        assert resp.status_code == 400 and body["success"] is False
        assert body["error"] == body["message"] == "처리 내용을 적어 주세요."
    resp = _done(client, oid, "가" * 501)
    assert resp.status_code == 400 and "500자" in resp.get_json()["error"]
    assert _snapshot(oid) == before
    assert _done(client, oid, "가" * 500).status_code == 200  # 500자는 된다


def test_installer_done_twice_is_409(client) -> None:
    oid, _user = _installer_done(client)
    before = _snapshot(oid)
    resp = _done(client, oid, "둘째 시도")
    body = resp.get_json()
    assert resp.status_code == 409 and body["success"] is False and body["error"] == body["message"]
    assert _snapshot(oid) == before


def test_installer_done_on_order_without_as_is_409(client) -> None:
    _login(client, role="STAFF", team="CONSTRUCTION")
    oid = _order(stage="COMPLETED")
    before = _snapshot(oid)
    resp = _done(client, oid)
    assert resp.status_code == 409 and resp.get_json()["success"] is False
    assert _snapshot(oid) == before


def test_installer_done_unknown_order_is_404(client) -> None:
    _login(client, role="STAFF", team="CONSTRUCTION")
    resp = _done(client, 987654321)
    assert resp.status_code == 404 and resp.get_json()["error"] == "주문을 찾을 수 없습니다."


def test_installer_done_needs_login_and_construction_or_office_team(client) -> None:
    oid = _open_as(client)
    before = _snapshot(oid)
    _login(client, role="STAFF", team="PRODUCTION")
    for resp in (_done(client, oid), _patch(client, oid), _cancel(client, oid)):
        assert resp.status_code == 403 and resp.get_json()["success"] is False
    with client.session_transaction() as sess:
        sess.clear()
    for resp in (_done(client, oid), _patch(client, oid), _cancel(client, oid)):
        assert resp.status_code in (401, 302)
    assert _snapshot(oid) == before


# ── 고치기 ──────────────────────────────────────────────────────────────────

def test_same_day_patch_changes_only_the_completion_text(client) -> None:
    oid, user = _installer_done(client)
    content_before = _sd(oid)["shipment"].get("as_content")
    resp = _patch(client, oid, "고친 가짜 내용")
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    lines = _completions(oid)
    assert len(lines) == 1 and lines[0]["text"] == "고친 가짜 내용"
    assert lines[0]["edited_by"] == user.name and lines[0]["edited_at"]
    assert body["data"]["log_id"] == lines[0]["id"]
    assert _sd(oid)["shipment"].get("as_content") == content_before
    assert cycle_status(_cycle(oid)) == "COMPLETED" and _cycle(oid)["completed_date"] == _today()


def test_patch_rejects_blank_note_and_missing_mark(client) -> None:
    oid, _user = _installer_done(client)
    before = _snapshot(oid)
    assert _patch(client, oid, "").status_code == 400
    assert _patch(client, oid, "가" * 501).status_code == 400
    assert _snapshot(oid) == before
    open_oid = _open_as(client)
    _login(client, role="STAFF", team="CONSTRUCTION")
    assert _patch(client, open_oid).status_code == 403  # 아직 안 끝난 건


def test_office_user_can_patch_and_cancel_on_the_same_day(client) -> None:
    oid, _user = _installer_done(client)
    _login(client)  # CS 사무실 — 쓴 사람이 아니어도 된다
    assert _patch(client, oid, "사무실이 고침").status_code == 200
    assert _completions(oid)[0]["text"] == "사무실이 고침"
    assert _cancel(client, oid).status_code == 200


# ── 취소 ────────────────────────────────────────────────────────────────────

def test_same_day_cancel_reopens_and_hides_the_line(client) -> None:
    oid, _user = _installer_done(client)
    resp = _cancel(client, oid)
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    assert body["data"] == {"as_status": "RECEIVED"}
    cycle = _cycle(oid)
    assert cycle_status(cycle) == "RECEIVED" and "completed_date" not in cycle and INSTALLER_DONE_KEY not in cycle
    assert _reload(oid).as_completed_date is None
    assert _completions(oid) == []
    hidden = _completions(oid, hidden=True)
    assert len(hidden) == 1 and hidden[0]["deleted"] is True and hidden[0]["text"] == NOTE  # 기록은 남는다
    assert len([e for e in _log(oid) if e.get("type") == "system" and e.get("text") == "AS 완료 취소"]) == 1
    # 취소한 뒤 다시 끝낼 수 있다.
    assert _done(client, oid, "다시 끝냄").status_code == 200
    assert len(_completions(oid)) == 1


def test_cancel_on_open_case_is_409_or_403_and_changes_nothing(client) -> None:
    oid = _open_as(client)
    _login(client, role="STAFF", team="CONSTRUCTION")
    before = _snapshot(oid)
    assert _cancel(client, oid).status_code == 403
    assert _snapshot(oid) == before


# ── 대조: 못 고치는 경우 ─────────────────────────────────────────────────────

def test_other_installer_cannot_patch_or_cancel_same_day(client) -> None:
    oid, _user = _installer_done(client)
    _login(client, role="STAFF", team="CONSTRUCTION")  # 다른 시공팀 사람
    before = _snapshot(oid)
    for resp in (_patch(client, oid), _cancel(client, oid)):
        body = resp.get_json()
        assert resp.status_code == 403 and body["success"] is False and body["error"] == body["message"]
        assert "다른 분" in body["error"]
    assert _snapshot(oid) == before


def test_next_day_patch_and_cancel_are_403_even_for_writer_and_office(client) -> None:
    oid, writer = _installer_done(client)
    writer_key = (writer.id, writer.username, writer.role)
    _set_completed_date(oid, "2000-01-01")
    before = _snapshot(oid)
    office = _login(client)
    office_key = (office.id, office.username, office.role)
    admin = _login(client, role="ADMIN", team=None)
    admin_key = (admin.id, admin.username, admin.role)
    for key in (writer_key, office_key, admin_key):
        with client.session_transaction() as sess:
            sess["user_id"], sess["username"], sess["role"] = key
        for resp in (_patch(client, oid), _cancel(client, oid)):
            body = resp.get_json()
            assert resp.status_code == 403 and "날이 지나" in body["error"]
    assert _snapshot(oid) == before


def test_office_finished_case_is_403_for_installer(client) -> None:
    oid = _open_as(client)
    _office_finish(client, oid)
    _login(client, role="STAFF", team="CONSTRUCTION")
    before = _snapshot(oid)
    for resp in (_patch(client, oid), _cancel(client, oid)):
        assert resp.status_code == 403 and "기사님이 직접" in resp.get_json()["error"]
    assert _snapshot(oid) == before


def test_completion_line_cannot_be_made_through_the_log_api(client) -> None:
    oid = _open_as(client)
    resp = client.post(f"/api/orders/{oid}/as/log", json={"type": "completion", "text": "몰래 만든 완료"})
    assert _completions(oid, hidden=True) == []
    assert INSTALLER_DONE_KEY not in _cycle(oid) and cycle_status(_cycle(oid)) != "COMPLETED"
    assert resp.status_code in (200, 400)


def test_office_reopen_clears_the_installer_mark(client) -> None:
    oid, _user = _installer_done(client)
    _login(client)
    resp = client.post(f"/api/orders/{oid}/as/reopen", json={"reason": "가짜 사유"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    cycle = _cycle(oid)
    assert cycle_status(cycle) == "RECEIVED" and INSTALLER_DONE_KEY not in cycle


# ── 3.3 열린 AS 다시 접수 막기 ────────────────────────────────────────────────

def test_construction_reregister_on_open_as_is_409_and_changes_nothing(client) -> None:
    oid = _open_as(client)
    _login(client, role="STAFF", team="CONSTRUCTION")
    before = _snapshot(oid)
    with mock.patch.object(*register_patch_target("push_as_room_after_register")) as pushed, \
            mock.patch.object(*register_patch_target("close_before_as_register")) as closer:
        resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "또 접수 시도"})
    body = resp.get_json()
    assert resp.status_code == 409 and body["success"] is False and body["error"] == body["message"]
    assert "AS 처리 완료" in body["error"]
    pushed.assert_not_called()
    closer.assert_not_called()
    assert _snapshot(oid) == before


def test_office_reregister_on_open_as_still_overwrites(client) -> None:
    oid = _open_as(client)
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "사무실이 다시 적음"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert _sd(oid)["shipment"]["as_content"] == "사무실이 다시 적음"
    assert len(_sd(oid)["as_lifecycle"]["cycles"]) == 1


def test_construction_new_registration_after_completion_still_opens_new_case(client) -> None:
    oid, _user = _installer_done(client)  # 지금 시공팀 로그인, 첫 건은 완료
    with mock.patch.object(*register_patch_target("push_as_room_after_register"), return_value={}):
        resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "둘째 가짜 증상"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    cycles = _sd(oid)["as_lifecycle"]["cycles"]
    assert len(cycles) == 2 and cycle_status(cycles[-1]) == "RECEIVED"
    # 시공팀이 막 새 건을 열어도, 첫 건의 완료 글은 그대로 남는다.
    assert len(_completions(oid)) == 1


def test_lock_recheck_blocks_when_the_day_passed_after_the_first_look(client) -> None:
    """첫 판정을 통과한 뒤 날이 넘어간 경우 — 잠근 sd 로 다시 보고 403 으로 막고 아무것도 안 바꾼다."""
    oid, _user = _installer_done(client)
    _set_completed_date(oid, "2000-01-01")
    before = _snapshot(oid)
    place = patch_target("_deny_message")
    real = getattr(*place)
    seen = {"n": 0}

    def _first_pass_then_real(*a, **k):
        # 잠그기 전 첫 판정(1번째 호출)만 통과시키고, 그 뒤 호출은 진짜 판정을 그대로 쓴다.
        seen["n"] += 1
        return "" if seen["n"] == 1 else real(*a, **k)

    with mock.patch.object(*place, side_effect=_first_pass_then_real):
        resp = _patch(client, oid)
    assert seen["n"] >= 2, "잠근 뒤 다시 판정하지 않았다"
    assert resp.status_code == 403 and "날이 지나" in resp.get_json()["error"]
    assert _snapshot(oid) == before
    seen["n"] = 0
    with mock.patch.object(*place, side_effect=_first_pass_then_real):
        resp = _cancel(client, oid)
    assert seen["n"] >= 2, "잠근 뒤 다시 판정하지 않았다"
    assert resp.status_code == 403 and "날이 지나" in resp.get_json()["error"]
    assert _snapshot(oid) == before


def test_completion_replay_with_same_key_returns_success_and_audits_once(client) -> None:
    """같은 멱등 열쇠로 완료를 두 번 보내도 둘 다 성공이고, 완료 글 · 감사 기록은 한 번만 남는다."""
    oid = _open_as(client)
    _login_assigned(client, oid)
    headers = {"Idempotency-Key": "fake-key-0001"}
    with mock.patch.object(*patch_target("_audit_as")) as audit:
        first = client.post(URL.format(oid), json={"note": NOTE}, headers=headers)
        second = client.post(URL.format(oid), json={"note": NOTE}, headers=headers)
    assert first.status_code == 200, first.get_data(as_text=True)
    assert second.status_code == 200, second.get_data(as_text=True)
    assert second.get_json()["success"] is True
    assert second.get_json()["data"]["log_id"] == first.get_json()["data"]["log_id"]
    assert len(_completions(oid)) == 1
    assert audit.call_count == 1
