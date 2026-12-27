"""도면 알림 · 푸시 발송을 막는 fixture — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

import pytest

from tests.support import drawing_handoff_paths as handoff


@pytest.fixture
def _quiet_push(monkeypatch):
    monkeypatch.setattr(*handoff.patch_target("transfer_emit"), lambda *a, **k: None)
    monkeypatch.setattr(*handoff.patch_target("cancel_emit"), lambda *a, **k: None)
    monkeypatch.setattr("foms.services.notifications.realtime_notifications.emit_erp_notification_to_users",
                        lambda *a, **k: None)
    monkeypatch.setattr("foms.services.notifications.push_sender.enqueue_push_for_notification",
                        lambda *a, **k: None)
