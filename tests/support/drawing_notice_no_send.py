"""도면 전달 알림 시험 — 폰 · 실시간 발송을 가짜로 바꾸는 fixture(두 시험 파일의 같은 복사본을 모았다).

시험 파일이 ``from tests.support.drawing_notice_no_send import no_outside_send as _no_outside_send`` 로 불러 쓴다.
"""

from __future__ import annotations

import pytest

from foms.services.notifications import push_sender, realtime_notifications
from foms.services.orders import as_drawing_notify
from tests.support import drawing_handoff_paths as handoff


@pytest.fixture(autouse=True)
def no_outside_send(monkeypatch):
    """폰 · 실시간은 가짜로 — 바깥으로 아무것도 안 나간다. 실시간 받는 사람은 모아 둔다."""
    sent: list[set[int]] = []

    def no_push(*_a, **_k):
        return {"enqueued": False}

    def keep_emit(user_ids, *_a, **_k):
        sent.append({int(u) for u in user_ids})

    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", no_push)
    monkeypatch.setattr(as_drawing_notify, "enqueue_push_for_notification", no_push)
    monkeypatch.setattr(realtime_notifications, "emit_erp_notification_to_users", keep_emit)
    monkeypatch.setattr(*handoff.patch_target("transfer_emit"), keep_emit)
    monkeypatch.setattr(*handoff.patch_target("cancel_emit"), keep_emit)
    return sent
