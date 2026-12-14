"""시공팀이 AS 를 접수하면 채널톡 AS방에도 바로 보낸다(사장님 2026-12-14 "시공팀이 AS 접수 시 채널톡 푸쉬도 자동으로").

대조군: 다른 팀(CS) · 관리자 접수는 보내지 않는다. 보내기가 실패해도 접수는 남는다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import pytest

import foms.api.channel.channel_integration as ci
from tests.domains.test_as_cancel import _login, _order, _reload


@pytest.fixture
def pushes(monkeypatch):
    calls: list[dict] = []
    result = {"body": ({"success": True}, 200)}

    def fake(db, payload, actor, **_kw):
        calls.append({**payload, "actor": actor.id})
        return result["body"]

    monkeypatch.setattr(ci, "run_manual_push", fake)
    return calls, result


def _register(client, oid):
    resp = client.post(f"/api/orders/{oid}/as/register",
                       json={"as_content": "가짜 문짝 처짐", "source_screen": "erp_construction_dashboard"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


def test_construction_member_register_pushes_as_room(client, pushes):
    calls, _ = pushes
    user = _login(client, role="STAFF", team="CONSTRUCTION")
    oid = _order(stage="CONSTRUCTION")
    body = _register(client, oid)
    assert body["success"] and body["channel_push"] == {"sent": True, "message": "AS방에 보냈습니다."}
    assert calls == [{"order_id": oid, "text": "", "push_kind": "as", "change_note": "", "actor": user.id}]


@pytest.mark.parametrize(("role", "team"), [("STAFF", "CS"), ("ADMIN", "CONSTRUCTION"), ("ADMIN", "CS")])
def test_other_registrants_do_not_push(client, pushes, role, team):
    calls, _ = pushes
    _login(client, role=role, team=team)
    body = _register(client, _order(stage="CONSTRUCTION"))
    assert body["success"] and "channel_push" not in body and calls == []


def test_push_failure_keeps_registration(client, pushes):
    _, result = pushes
    result["body"] = ({"success": False, "message": "채널톡 환경변수가 없습니다"}, 503)
    _login(client, role="STAFF", team="CONSTRUCTION")
    oid = _order(stage="CONSTRUCTION")
    body = _register(client, oid)
    assert body["success"] and body["channel_push"]["sent"] is False
    assert _reload(oid).status == "AS_RECEIVED"
