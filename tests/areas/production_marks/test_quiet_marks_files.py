"""펜 기록 값 검사 · 그림 합치기 · 검수 사진 저장 · 펜 그림 복사의 드문 거절을 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

import io
import logging
from types import SimpleNamespace
from typing import Any, Callable

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

from foms.areas.production_marks.queries import inspect_photo_write as new_photo
from foms.areas.production_marks.schemas.inspect_photo_write import PhotoJob as NewPhotoJob
from foms.areas.production_marks.service import drawing_note_write as new_note
from foms.areas.production_marks.service import request_pen_copy as new_copy
from foms.services.production import drawing_note_write as old_note
from foms.services.production import inspect_photo_write as old_photo
from foms.services.production import request_pen_copy as old_copy


def _outcome(call: Callable[[], Any]) -> tuple[Any, ...]:
    try:
        return "ok", call()
    except Exception as exc:  # noqa: BLE001 — 두 코드의 거절을 값으로 바꿔 견준다
        return type(exc).__name__, getattr(exc, "status", None), getattr(exc, "code", None), str(exc)


def _png(size: tuple[int, int] = (4, 4)) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", size, (0, 0, 0, 0)).save(out, "PNG")
    return out.getvalue()


def _pen(**extra: Any) -> dict[str, Any]:
    return {"type": "pen", "points": [0, 0, 1, 1], "stroke": new_note.INK_COLORS[0], "strokeWidth": 3, **extra}


@pytest.mark.parametrize("obj", [
    _pen(stroke=True), _pen(stroke="#123456"), _pen(opacity=0.5), _pen(opacity=True), _pen(opacity=1),
    _pen(stroke=new_note.HIGHLIGHT_COLORS[0], opacity=0.9), _pen(stroke=new_note.HIGHLIGHT_COLORS[0], opacity="0.4"),
    _pen(stroke=new_note.HIGHLIGHT_COLORS[0], opacity=0.4),
    {"type": "rect", "x": 1, "y": 1, "w": 0, "h": 2, "fill": new_note.WHITE_COLOR},
    {"type": "rect", "x": 1, "y": 1, "w": 2, "h": -1, "fill": new_note.WHITE_COLOR},
    {"type": "rect", "x": 1, "y": 1, "w": 2, "h": 2, "fill": new_note.WHITE_COLOR},
])
def test_pen_objects_are_checked_like_old_code(obj: dict[str, Any]) -> None:
    assert _outcome(lambda: new_note.clean_objects([dict(obj)])) == _outcome(lambda: old_note.clean_objects([dict(obj)]))


def test_too_large_base_picture_is_refused_like_old_code(monkeypatch) -> None:
    for module in (old_note, new_note):
        monkeypatch.setattr(module, "MAX_BASE_PIXELS", 4)
    old, new = (_outcome(lambda m=module: m.compose_note_png(_png(), _png())) for module in (old_note, new_note))
    assert new == old
    assert old[2] == "SAVE_FAILED"


def test_note_without_ink_is_refused_like_old_code(monkeypatch) -> None:
    db, answers = SimpleNamespace(rollback=lambda: None), []
    for module in (old_note, new_note):
        monkeypatch.setattr(module, "_ready_to_save", lambda *a, **k: (None, None, 1, None, None))
        job = module.NoteJob(order_id=1, key="a", seen_version=0, objects=[_pen()], base_w=100, base_h=100, ink=b"")
        answers.append(_outcome(lambda m=module, j=job: m.save_note(db, None, j)))
    assert answers[1] == answers[0]
    assert answers[0][2] == "BAD_REQUEST"


@pytest.mark.parametrize("order", [
    None,
    SimpleNamespace(status="DELETED", deleted_at=None, is_erp_order=True),
    SimpleNamespace(status="PRODUCTION", deleted_at=None, is_erp_order=False),
])
def test_missing_order_photo_is_refused_like_old_code(order: Any) -> None:
    old = _outcome(lambda: old_photo._alive_order(None, order))
    assert _outcome(lambda: new_photo.alive_order(None, order)) == old
    assert old[1] == 404


def _storing(monkeypatch, *, heic_error: str | None, saved: dict[str, Any], removed: bool = True) -> list[tuple[Any, ...]]:
    storage = SimpleNamespace(upload_file=lambda *a: saved, delete_file=lambda key: removed)
    answers = []
    for module, job_type in ((old_photo, old_photo.PhotoJob), (new_photo, NewPhotoJob)):
        monkeypatch.setattr(module, "get_storage", lambda: storage)
        monkeypatch.setattr(module, "jpeg_if_heic_inside", lambda file: (file, heic_error))
        job = job_type(1, "a", FileStorage(stream=io.BytesIO(_png()), filename="a.png"))
        answers.append(_outcome(lambda m=module, j=job: m._store(j)))
    return answers


@pytest.mark.parametrize("heic_error, saved", [
    ("변환하지 못했어요.", {"success": True, "key": "k"}),
    (None, {"success": False}),
    (None, {"success": True}),
])
def test_unsaved_photo_is_refused_like_old_code(heic_error: str | None, saved: dict[str, Any], monkeypatch) -> None:
    old, new = _storing(monkeypatch, heic_error=heic_error, saved=saved)
    assert new == old
    assert old[0] == "MarkRefusal"


def test_leftover_photo_is_logged_like_old_code(monkeypatch, caplog) -> None:
    storage = SimpleNamespace(delete_file=lambda key: False)
    lines = []
    for module, job_type in ((old_photo, old_photo.PhotoJob), (new_photo, NewPhotoJob)):
        monkeypatch.setattr(module, "get_storage", lambda: storage)
        job = job_type(7, "a", None, uploaded=["orders/7/production/x.png"])
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            module.discard_uploads(job)
        lines.append(([(r.levelno, r.getMessage()) for r in caplog.records], job.uploaded))
    assert lines[1] == lines[0]
    assert lines[0][0] and lines[0][1] == []


def test_pen_note_without_write_right_is_refused_like_old_code(monkeypatch) -> None:
    monkeypatch.delenv("FOMS_PRODUCTION_PEN_RECORD", raising=False)
    user = SimpleNamespace(id=1, role="STAFF", team="PRODUCTION")
    old, new = (_outcome(lambda m=module: m.check_pen_note(None, 1, user, 1, [])) for module in (old_copy, new_copy))
    assert new == old
    assert old[1] == 403


@pytest.mark.parametrize("changed, status", [
    ({}, None), ({"order_id": 2}, 400), ({"owner_user_id": None}, 403), ({"owner_user_id": 9}, 403),
    ({"drawing_key": "b"}, 400), ({"attachment_id": None}, 409),
])
def test_pen_note_of_someone_else_is_refused_like_old_code(changed: dict[str, Any], status: int | None,
                                                           monkeypatch) -> None:
    row = SimpleNamespace(**{"order_id": 1, "owner_user_id": 5, "drawing_key": "a", "attachment_id": 3, **changed})
    picture = SimpleNamespace(deleted_at=None, storage_key="p")
    db = SimpleNamespace(get=lambda model, key: picture if key == 3 else row)
    answers = []
    for module in (old_copy, new_copy):
        monkeypatch.setattr(module.pen_record, "can_write", lambda user: True)
        answers.append(_outcome(lambda m=module: m.check_pen_note(
            db, 1, SimpleNamespace(id=5), 7, [{"key": "a"}])))
    if status is None:
        assert answers == [("ok", (row, picture))] * 2
    else:
        assert answers[1] == answers[0] and answers[0][1] == status


@pytest.mark.parametrize("data, saved, rejects", [
    (None, {"success": True, "key": "k"}, []),
    (b"x", {"success": False}, []),
    (b"x", {"success": True, "key": "k"}, ["경로가 틀렸어요"]),
])
def test_failed_pen_copy_is_refused_like_old_code(data: bytes | None, saved: dict[str, Any], rejects: list[str],
                                                  monkeypatch) -> None:
    row, picture = SimpleNamespace(drawing_no=1, owner_name="홍길동"), SimpleNamespace(storage_key="p")
    answers = []
    for module in (old_copy, new_copy):
        deleted: list[str] = []
        storage = SimpleNamespace(read_file_bytes=lambda key: data, upload_file=lambda *a: saved, delete_file=deleted.append)
        monkeypatch.setattr(module, "normalize_revision_files", lambda order_id, files: ([], rejects))
        answers.append((_outcome(lambda m=module, s=storage: m.copy_note_picture(s, 1, row, picture, by_name="김철수",
                                                                                   at="2027-01-02T00:00:00")), deleted))
    assert answers[1] == answers[0]
    assert answers[0][0][0] == "RequestRefusal"
