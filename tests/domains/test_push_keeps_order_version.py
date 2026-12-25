"""PUSH 를 보낸 뒤 [저장]하면, 혼자 쓰는데도 '다른 사용자가 먼저 수정했습니다'라고 묻던 것(2026-12-25).

PUSH 는 보낸 기록을 적으면서 주문 번호(mutation_version)를 올린다. 서버가 올리기 앞 · 뒤 번호를 알려 주고, 화면은 앞 번호가
자기가 본 번호일 때만 새 번호를 이어받는다. 채널톡에는 보내지 않는다(가짜 전송). 이름 · 번호는 지어낸 것.
"""
from __future__ import annotations

import pytest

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


def test_saving_after_push_does_not_ask() -> None:
    """PUSH 와 [저장]을 실제 스크립트로 눌러 본다 — 다른 직원이 고쳤을 때만 묻는다."""
    run_wdcalculator_node_check("tests/support/erp_order_push_node_checks.js")
