"""도면팀 펜 최종 저장 — 잠금 · 실패 뒤처리(설계서 2026-12-19 태블릿 펜 §5 · §9 5단계).

* 합친 그림 올리기는 행 잠금 **전에** 한다. GET 은 행을 잠그지 않는다.
* 올리는 사이 주문이 바뀌었으면 409 ``NOTE_CHANGED`` 로 거절하고 올린 그림을 지운다.
* 전달이 커밋되기 전에 실패하면 올린 그림을 지운다. 커밋된 뒤 뒷일에서 실패하면 지우지 않는다(이미 최종 도면이다).
* 지우기가 실패해도 응답은 그대로고 로그가 남는다.

되돌리면 실패: 잠근 채 올리기 · 바뀐 주문에 덮어쓰기 · 커밋 뒤 예외에 최종 도면 파일 지우기 · 지우기 실패가 500 으로 번짐.
"""
from __future__ import annotations

import io
import json

import pytest
from PIL import Image, ImageDraw

import foms.api.drawing.final_pen as final_pen_api
from db import db_session
from foms.services.orders import final_pen_save
from models import Order
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 픽스처
    CapturingStorage,
    key,
    login,
    make_order,
    quiet,
    sd_of,
    team,
)


def _png(size=(200, 140), *, top_only: bool = False) -> bytes:
    image = Image.new("RGBA", size, (0, 0, 0, 0) if top_only else (255, 255, 255, 255))
    ImageDraw.Draw(image).rectangle([0, 0, size[0], 7] if top_only else [100, 0, 200, 140], fill=(225, 29, 29, 255))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


class _Storage(CapturingStorage):
    """올리기 · 지우기를 차례대로 적어 두는 가짜 저장소."""

    def __init__(self, events: list[str]) -> None:
        super().__init__()
        self.events, self.deleted = events, []

    def upload_file(self, file_obj, filename, folder):
        self.events.append("upload")
        return super().upload_file(file_obj, filename, folder)

    def delete_file(self, k):
        self.deleted.append(k)
        return super().delete_file(k)


@pytest.fixture
def events() -> list[str]:
    return []


@pytest.fixture
def storage(monkeypatch, events):
    monkeypatch.setenv("FOMS_DRAWING_FINAL_PEN", "1")
    fake = _Storage(events)
    monkeypatch.setattr("foms.services.orders.final_pen_save.get_storage", lambda: fake)
    real_lock = final_pen_api.lock_order_row

    def lock(db, order_id):
        events.append("lock")
        return real_lock(db, order_id)

    monkeypatch.setattr(final_pen_api, "lock_order_row", lock)
    return fake


def _order(team, fake) -> int:
    oid = make_order(2, stage="CONFIRM", assignees=(team.drawer.id,))
    for f in sd_of(oid)["drawing_current_files"]:
        fake.store[f["key"]] = _png()
    return oid


def _put(client, oid: int, sheet_key: str):
    payload = json.dumps({"key": sheet_key, "seen_key": sheet_key})
    data = {"payload": (io.BytesIO(payload.encode("utf-8")), "payload.json"),
            "ink": (io.BytesIO(_png(top_only=True)), "ink.png")}
    return client.put(f"/api/orders/{oid}/final-pen", data=data, content_type="multipart/form-data")


def _uploaded(fake: _Storage, oid: int) -> list[str]:
    return [k for k in fake.store if k.startswith(f"orders/{oid}/drawing/")]


def test_get_does_not_lock_and_put_uploads_before_locking(client, quiet, team, storage, events):
    oid = _order(team, storage)
    login(client, team.drawer)
    assert client.get(f"/api/orders/{oid}/final-pen").status_code == 200
    assert events == []                                     # GET 은 행을 잠그지 않는다
    assert _put(client, oid, key(oid, "s0")).status_code == 200
    assert events == ["upload", "lock"]                     # 합치기 · 올리기를 마친 뒤에 잠근다


def test_order_changed_while_uploading_is_409_and_the_picture_is_removed(client, quiet, team, storage, monkeypatch):
    oid = _order(team, storage)
    real_store = final_pen_save.store_final_picture

    def store_then_someone_writes(*args, **kwargs):
        new_key = real_store(*args, **kwargs)
        order = db_session.get(Order, oid)
        order.mutation_version = int(order.mutation_version or 0) + 1   # 올리는 사이 다른 사람이 이 주문을 고침
        db_session.commit()
        return new_key

    monkeypatch.setattr(final_pen_save, "store_final_picture", store_then_someone_writes)
    login(client, team.drawer)
    before = [f["key"] for f in sd_of(oid)["drawing_current_files"]]
    resp = _put(client, oid, key(oid, "s0"))
    assert resp.status_code == 409 and resp.get_json()["data"]["code"] == "NOTE_CHANGED"
    assert [f["key"] for f in sd_of(oid)["drawing_current_files"]] == before
    assert _uploaded(storage, oid) == [] and len(storage.deleted) == 1


def test_failure_before_commit_removes_the_picture(client, quiet, team, storage, monkeypatch):
    oid = _order(team, storage)

    def boom(*_a, **_k):
        raise RuntimeError("가짜 쓰기 실패")

    monkeypatch.setattr("foms.api.drawing.erp_orders_drawing.execute_single_order_write", boom)
    login(client, team.drawer)
    resp = _put(client, oid, key(oid, "s0"))
    assert resp.status_code == 500
    assert key(oid, "s0") in [f["key"] for f in sd_of(oid)["drawing_current_files"]]
    assert _uploaded(storage, oid) == [] and len(storage.deleted) == 1


def test_failure_after_commit_keeps_the_final_picture(client, quiet, team, storage, monkeypatch):
    oid = _order(team, storage)

    def boom(*_a, **_k):
        raise RuntimeError("가짜 알림 실패")

    monkeypatch.setattr("foms.api.drawing.erp_orders_drawing.notify_partner_drawing_ready", boom)
    login(client, team.drawer)
    resp = _put(client, oid, key(oid, "s0"))
    body = resp.get_json()
    assert resp.status_code == 200, body
    new_key = body["data"]["current_key"]
    assert new_key in storage.store and storage.deleted == []     # 최종 도면이 된 파일은 지우지 않는다
    assert [f["key"] for f in sd_of(oid)["drawing_current_files"]][0] == new_key
    assert body["data"]["handover"]["uploaded"] == 1


def test_discard_failure_is_logged_and_does_not_raise(monkeypatch):
    logged: list[str] = []

    class Broken:
        def delete_file(self, _k):
            raise OSError("가짜 지우기 실패")

    monkeypatch.setattr(final_pen_save, "get_storage", lambda: Broken())
    monkeypatch.setattr(final_pen_save, "log_handled_exception", logged.append)
    final_pen_save.discard_picture("orders/1/drawing/drawing1_final_pen.png")
    final_pen_save.discard_picture("")
    assert len(logged) == 1 and "drawing1_final_pen.png" in logged[0]
