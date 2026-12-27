"""첨부 올리기: R2 를 부르는 동안 DB 트랜잭션을 쥐고 있지 않다(설계서 railway-risk 3.1 연결 놓기).

순서: 권한 · 검증(읽기) → 트랜잭션 끝내기 → R2 올리기 → 새 트랜잭션에서 주문 · 순서 번호를 다시 읽어 적기
→ 적다가 실패하면 올린 파일 지우기(지우기 실패는 기록만).
"""

from __future__ import annotations

import io
from datetime import date

import pytest
from werkzeug.security import generate_password_hash

import foms.services.storage as storage_module
from db import db_session
from models import Order, OrderAttachment, User
from tests.support.attachments_paths import upload_routes as order_routes


class _Storage:
    storage_type = "r2"

    def __init__(self) -> None:
        self.uploaded: list[str] = []
        self.deleted: list[str] = []
        self.in_txn_at_upload: list[bool] = []
        self.delete_raises = False
        self.scheduled: list[tuple] = []

    def upload_file(self, file_obj, filename, folder="uploads"):
        self.in_txn_at_upload.append(bool(db_session().in_transaction()))
        key = f"{folder}/u{len(self.uploaded) + 1}_{filename}"
        self.uploaded.append(key)
        return {"success": True, "key": key, "filename": key.rsplit("/", 1)[-1]}

    def get_file_type(self, filename):
        return "image" if filename.lower().endswith((".png", ".jpg", ".jpeg")) else "file"

    def delete_file(self, key):
        if self.delete_raises:
            raise RuntimeError("R2 삭제 실패")
        self.deleted.append(key)
        return True


@pytest.fixture
def storage(monkeypatch):
    fake = _Storage()
    monkeypatch.setattr(storage_module, "_storage_instance", fake)
    monkeypatch.setattr(order_routes, "schedule_order_attachment_thumbnail_generation", lambda *a: fake.scheduled.append(a))
    return fake


def _setup(client, name: str) -> int:
    u = User(username=name, password=generate_password_hash("pw"), role="STAFF", team="DRAWING", name=name, is_active=True)
    db_session.add(u)
    db_session.commit()
    o = Order(
        received_date=date.today().strftime("%Y-%m-%d"), customer_name="연결고객", phone="010-2020-2020",
        address="Seoul", product="붙박이장", status="DRAWING", manager_name="영업", is_erp_order=True,
        erp_stage_code="DRAWING",
        structured_data={"workflow": {"stage": "DRAWING"}, "drawing_status": "PENDING"},
    )
    db_session.add(o)
    db_session.commit()
    oid = o.id
    with client.session_transaction() as s:
        s["user_id"], s["username"], s["role"] = u.id, u.username, u.role
    return oid


def _post(client, oid: int, category: str = "measurement", name: str = "site.jpg"):
    return client.post(
        f"/api/orders/{oid}/attachments",
        data={"file": (io.BytesIO(b"\x89PNG fake"), name), "category": category},
        content_type="multipart/form-data",
    )


def test_session_is_outside_transaction_while_uploading_to_storage(client, storage):
    oid = _setup(client, "rel_ok")
    res = _post(client, oid)
    assert res.status_code == 200, res.get_json()
    assert storage.in_txn_at_upload == [False]
    assert db_session.query(OrderAttachment).filter_by(order_id=oid).count() == 1
    assert storage.deleted == []


def test_uploaded_file_is_deleted_when_db_write_fails(client, storage, monkeypatch):
    oid = _setup(client, "rel_fail")

    def _boom(*a, **k):
        raise RuntimeError("적기 실패")

    monkeypatch.setattr(order_routes, "emit_attachment_event", _boom)
    res = _post(client, oid)
    assert res.status_code == 500
    assert storage.uploaded and set(storage.uploaded) <= set(storage.deleted)
    assert storage.scheduled == []  # 행이 안 남으면 썸네일도 맡기지 않는다
    assert db_session.query(OrderAttachment).filter_by(order_id=oid).count() == 0


def test_delete_failure_is_only_logged(client, storage, monkeypatch):
    oid = _setup(client, "rel_delfail")
    monkeypatch.setattr(order_routes, "emit_attachment_event", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    storage.delete_raises = True
    logged: list[str] = []
    monkeypatch.setattr(order_routes, "log_handled_exception", lambda *a, **k: logged.append(str(a)))
    res = _post(client, oid)
    assert res.status_code == 500
    assert any("올린 파일 지우기 실패" in m for m in logged), logged


def test_as_upload_retakes_anchor_lock_in_second_transaction(client, storage, monkeypatch):
    """첫 commit 으로 풀린 AS 잠금을 올린 뒤 새 트랜잭션에서 다시 잡고, 그 뒤에 번호를 센다."""
    oid = _setup(client, "rel_aslock")
    admin = db_session.query(User).filter_by(username="rel_aslock").one()
    admin.role = "ADMIN"
    db_session.commit()
    with client.session_transaction() as sess:
        sess["role"] = "ADMIN"
    events: list[tuple] = []
    real_resolve = order_routes.resolve_as_sort_order

    monkeypatch.setattr(order_routes, "lock_as_upload_anchor", lambda db, order_id: events.append(("lock", order_id, len(storage.uploaded))))

    def _spy_resolve(*a, **k):
        events.append(("resolve", a[1], len(storage.uploaded)))
        return real_resolve(*a, **k)

    monkeypatch.setattr(order_routes, "resolve_as_sort_order", _spy_resolve)
    res = _post(client, oid, category="as", name="as.jpg")
    assert res.status_code == 200, res.get_json()
    # 올리기(uploaded=1) 뒤의 번호 세기 앞에 같은 주문 키로 잠금이 있어야 한다.
    after_upload = [e for e in events if e[2] == 1]
    assert [e[0] for e in after_upload] == ["lock", "resolve"], events
    assert after_upload[0][1] == oid


def test_non_as_upload_does_not_take_anchor_lock(client, storage, monkeypatch):
    oid = _setup(client, "rel_nolock")
    taken: list[int] = []
    monkeypatch.setattr(order_routes, "lock_as_upload_anchor", lambda db, order_id: taken.append(order_id))
    assert _post(client, oid).status_code == 200
    assert taken == []
