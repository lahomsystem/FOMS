"""PUSH 를 보낸 뒤 [저장]하면, 혼자 쓰는데도 '다른 사용자가 먼저 수정했습니다'라고 묻던 것(2026-12-25).

PUSH 는 보낸 기록을 적으면서 주문 번호(mutation_version)를 올린다. 서버가 올리기 앞 · 뒤 번호를 알려 주고, 화면은 앞 번호가
자기가 본 번호일 때만 새 번호를 이어받는다. 묻지 않고 저장되는 만큼, 화면이 든 옛 PUSH 기록이 새 기록을 덮어서도 안 된다 —
덮으면 같은 AS 를 다시 보낼 때 [수정]이 아니라 새 AS 접수로 또 나간다. 채널톡에는 보내지 않는다(가짜 전송). 이름 · 번호는 지어낸 것.
"""
from __future__ import annotations

import pytest

from db import db_session
import foms.api.channel.channel_integration as channel_integration
from tests.contracts.wdcalculator._node_runner import run_wdcalculator_node_check
from tests.domains.test_channel_writer import (
    _fake_dispatch_factory, _FakeEstimateStorage, _FakeStorage, _fresh, _login_admin, _make_order, _png_upload,
)


@pytest.mark.parametrize(("path", "storage"), [
    ("/api/channel/push-manual", _FakeStorage), ("/api/channel/push-estimate", _FakeEstimateStorage),
])
def test_push_answers_with_the_version_before_and_after(client, monkeypatch, path, storage) -> None:
    _login_admin(client)
    monkeypatch.setenv("CHANNEL_GROUP_MEASUREMENT", "group-1")
    monkeypatch.setenv("CHANNEL_GROUP_ESTIMATE", "group-2")
    monkeypatch.setattr(channel_integration, "is_configured", lambda: True)
    monkeypatch.setattr(channel_integration, "get_storage", storage)
    monkeypatch.setattr(channel_integration, "dispatch_order_event", _fake_dispatch_factory("msg-version"))
    oid = _make_order()
    before = _fresh(oid).mutation_version
    if path.endswith("estimate"):
        resp = client.post(path, data={"order_id": str(oid), "image": _png_upload()},
                           content_type="multipart/form-data")
    else:
        resp = client.post(path, json={"order_id": oid, "text": "보낼 글"})
    body = resp.get_json()
    assert body["success"] is True, body
    assert (body["base_mutation_version"], body["mutation_version"]) == (before, before + 1)
    assert _fresh(oid).mutation_version == before + 1


PUSH_KEYS = [f"channeltalk_push{kind}" for kind in (
    "", "_drawing", "_estimate", "_as", "_measure_room", "_drawing_room", "_as_drawing_room", "_urgent_measure")]


def _write(oid: int, **push) -> None:
    order = _fresh(oid)
    order.structured_data = {**(order.structured_data or {}), **push}
    db_session.commit()


def _save_form(client, oid: int, push: dict) -> dict:
    """주문 화면의 [저장]을 흉내 낸다 — 폼 내용에 화면이 들고 있던 PUSH 기록을 실어 보낸다."""
    form = {"workflow": {"stage": "RECEIVED"}, "parties": {"customer": {"name": "지어낸 손님", "phone": "010-0000-0000"}},
            "site": {"address_full": "지어낸 주소", "address_main": "지어낸 주소"},
            "items": [{"product_name": "붙박이장"}], **push}
    resp = client.put(f"/api/orders/{oid}/structured", json={"structured_data": form},
                      headers={"If-Match": str(_fresh(oid).mutation_version)})
    assert resp.status_code == 200, resp.get_json()
    saved = _fresh(oid).structured_data
    assert saved["parties"]["customer"]["name"] == "지어낸 손님"
    return saved


@pytest.mark.parametrize("key", PUSH_KEYS)
@pytest.mark.parametrize("on_screen", [{"pushed": True}, {"pushed": True, "message_id": "msg-old", "as_cycle_id": "c1"}])
def test_saving_the_form_keeps_the_push_record(client, key, on_screen) -> None:
    """화면이 옛 기록을 실어 저장해도(고치기 전에 열어 둔 탭) 서버에 적힌 새 기록이 남는다."""
    _login_admin(client)
    oid = _make_order()
    new = {"pushed": True, "message_id": "msg-new", "as_cycle_id": "c2", "attachment_ids": [7],
           "change_log": [{"note": "치수 고침"}]}
    _write(oid, **{key: new})
    assert _save_form(client, oid, {key: on_screen})[key] == new


def test_the_form_cannot_make_a_push_record(client) -> None:
    """보낸 적 없는 주문에 폼이 '보냈다'고 적을 수 없다."""
    _login_admin(client)
    assert "channeltalk_push" not in _save_form(client, _make_order(), {"channeltalk_push": {"pushed": True}})


def test_saving_after_push_does_not_ask() -> None:
    """PUSH 와 [저장]을 실제 스크립트로 눌러 본다 — 다른 직원이 고쳤을 때만 묻는다."""
    run_wdcalculator_node_check("tests/support/erp_order_push_node_checks.js")
