"""마법사 부가 쓰기의 커밋 뒤 파일 삭제는 공통 판정(drawing_key_safety)을 거친다(2026-09-30).

* 시트 PNG 재저장: 같은 sheet_id 의 옛 대기 파일이 이미 전달돼 현재본(drawing_current_files)
  이 가리키고 있으면 지우지 않는다. 아무 곳도 안 쓰면 지운다(음성 대조군).
"""

from __future__ import annotations

import copy
import io
from datetime import date

import pytest
from sqlalchemy.orm.attributes import flag_modified

import foms.api.drawing.wizard as wizard_api
from db import db_session
from models import Order
from tests.support.users import create_user

def _user(username, role, team):
    return create_user(username, role=role, team=team, returns="tuple")


class _Storage:
    """삭제·업로드를 기록만 하는 가짜 스토리지(실제 R2 접근 없음)."""

    def __init__(self):
        self.deleted: list[str] = []
        self.uploaded: list[str] = []

    def delete_file(self, key):
        self.deleted.append(key)
        return True

    def upload_file(self, file_obj, filename, folder="uploads"):
        key = f"{folder}/{filename}"
        self.uploaded.append(key)
        return {"success": True, "key": key}


@pytest.fixture
def storage(monkeypatch):
    fake = _Storage()
    monkeypatch.setattr(wizard_api, "get_storage", lambda: fake)
    return fake


def _as(client, user):
    uid, username, role = user
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = uid, username, role


def _order(sales_id, drafter_id):
    sd = {
        "parties": {"customer": {"name": "키고객", "phone": "010-1111-2222"},
                    "manager": {"name": "영업"}},
        "site": {"address_main": "서울 강남구", "address_full": "서울 강남구"},
        "items": [{"product_name": "붙박이장"}],
        "workflow": {"stage": "DRAWING"},
        "drawing_status": "IN_PROGRESS",
        "assignments": {"sales_assignee_user_ids": [sales_id],
                        "drawing_assignee_user_ids": [drafter_id]},
    }
    order = Order(received_date=date.today().strftime("%Y-%m-%d"), customer_name="키고객",
                  phone="010-1111-2222", address="서울", product="붙박이장", status="DRAWING",
                  manager_name="영업", is_erp_order=True, erp_stage_code="DRAWING",
                  structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _patch_sd(oid, fn):
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    fn(sd)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _sd(oid):
    db_session.expire_all()
    return dict(db_session.get(Order, oid).structured_data or {})


def _export_key(oid, name):
    return f"orders/{oid}/drawing_wizard/exports/{name}"


def _post_png(client, oid, name):
    return client.post(f"/api/orders/{oid}/drawing-wizard/sheet-png",
                       data={"file": (io.BytesIO(b"\x89PNG\r\n\x1a\nfake"), name),
                             "sheet_id": "s-1", "sheet_name": "시트1"},
                       content_type="multipart/form-data")


def _setup(prefix):
    sales = _user(f"{prefix}_sales", "STAFF", "SALES")
    drafter = _user(f"{prefix}_draw", "STAFF", "DRAWING")
    return drafter, _order(sales[0], drafter[0])


def _seed_pending(oid, old_key, *, transferred: bool):
    def _fn(sd):
        sd["drawing_wizard"] = {"pending": {"s-1": {"key": old_key, "filename": "old.png",
                                                    "sheet_name": "시트1"}}}
        if transferred:
            sd["drawing_current_files"] = [{"key": old_key, "filename": "old.png"}]
    _patch_sd(oid, _fn)


# ── 시트 PNG 재저장 ─────────────────────────────────────────────────────────


def test_sheet_png_resave_keeps_old_key_referenced_by_current_files(client, storage):
    """옛 대기 key 가 전달된 현재본에 있으면 재저장해도 지우지 않는다(새 key 는 pending 에)."""
    drafter, oid = _setup("ks1")
    old_key = _export_key(oid, "old.png")
    _seed_pending(oid, old_key, transferred=True)

    _as(client, drafter)
    r = _post_png(client, oid, "new.png")
    assert r.status_code == 200, r.get_json()
    new_key = _export_key(oid, "new.png")
    assert r.get_json()["data"]["key"] == new_key
    assert old_key not in storage.deleted
    assert storage.deleted == []
    sd = _sd(oid)
    assert sd["drawing_wizard"]["pending"]["s-1"]["key"] == new_key
    assert [f["key"] for f in sd["drawing_current_files"]] == [old_key]


def test_sheet_png_resave_deletes_unreferenced_old_key(client, storage):
    """음성 대조군 — 옛 대기 key 를 아무 기록도 안 쓰면 커밋 뒤 지운다."""
    drafter, oid = _setup("ks2")
    old_key = _export_key(oid, "old.png")
    _seed_pending(oid, old_key, transferred=False)

    _as(client, drafter)
    r = _post_png(client, oid, "new.png")
    assert r.status_code == 200, r.get_json()
    assert storage.deleted == [old_key]
    assert _sd(oid)["drawing_wizard"]["pending"]["s-1"]["key"] == _export_key(oid, "new.png")
