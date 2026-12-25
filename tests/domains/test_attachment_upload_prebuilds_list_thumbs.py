"""첨부 사진을 올리는 순간 목록 작은 그림(320) · 창 중간 그림(640)을 워커에 미리 맡긴다.

처음 여는 사람이 원본(평균 2.4MB)을 받아 완료 탭이 멈추던 것(2026-12-15 운영 실측) — 모든 업로드 길이
``schedule_order_attachment_thumbnail_generation`` 하나로 모이므로 그 한 곳을 지킨다.
"""

from __future__ import annotations

from foms.services.files.list_thumb import LIST_THUMB_SIZES
from tests.support.attachments_paths import attachment_thumbnail as mod


def _capture(monkeypatch):
    calls = []
    monkeypatch.setattr(mod, "schedule_list_thumb", lambda key, size=320: calls.append((key, size)) or True)
    monkeypatch.setattr("foms.services.jobs.queue.enqueue_thumbnail_generation", lambda *a, **k: True)
    return calls


def test_upload_schedules_every_list_thumb_size(monkeypatch):
    calls = _capture(monkeypatch)
    mod.schedule_order_attachment_thumbnail_generation(7, "orders/7/attachments/a.jpg")
    assert sorted(size for _, size in calls) == sorted(LIST_THUMB_SIZES)
    assert {key for key, _ in calls} == {"orders/7/attachments/a.jpg"}
    assert 640 in LIST_THUMB_SIZES  # 완료 사진 창이 먼저 띄우는 중간 크기


def test_queue_failure_does_not_break_upload(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("redis down")

    monkeypatch.setattr(mod, "schedule_list_thumb", boom)
    monkeypatch.setattr("foms.services.jobs.queue.enqueue_thumbnail_generation", lambda *a, **k: True)
    mod.schedule_order_attachment_thumbnail_generation(7, "orders/7/attachments/a.jpg")  # 예외 없이 지나간다


def test_empty_key_schedules_nothing(monkeypatch):
    calls = _capture(monkeypatch)
    mod.schedule_order_attachment_thumbnail_generation(7, "")
    assert calls == []
