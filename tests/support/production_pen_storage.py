"""펜 기록 시험이 쓰는 저장소 대역."""
from __future__ import annotations

from itertools import count

import pytest

from tests.support.production_marks_paths import module

_seq = count(1)


class FakeStorage:
    """저장소 대역 — 바이트를 사전에 둔다(디스크 · R2 를 건드리지 않는다)."""

    storage_type = "local"

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.deleted: list[str] = []

    def read_file_bytes(self, key: str):
        return self.objects.get(key)

    def upload_file(self, file_obj, filename, folder="uploads"):
        key = f"{folder}/{next(_seq):04d}_{filename}"
        file_obj.seek(0)
        self.objects[key] = file_obj.read()
        return {"success": True, "key": key}

    def delete_file(self, key: str) -> bool:
        self.deleted.append(key)
        self.objects.pop(key, None)
        return True


@pytest.fixture
def storage(monkeypatch):
    fake = FakeStorage()
    monkeypatch.setattr(module("drawing_note_write"), "get_storage", lambda: fake)
    return fake
