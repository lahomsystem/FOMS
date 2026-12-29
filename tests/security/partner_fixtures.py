"""협력사 화면 테스트 공용 준비물(PARTNER-02·03) — test_partner_portal*.py 가 같이 쓴다."""
from __future__ import annotations

import hashlib
import io
import itertools

import pytest

from db import db_session
from models import Order, OrderMutationReceipt, PartnerOrg, User
from tests.support import partner_admin_paths, partner_portal_paths
from tests.support.client_helpers import client_for_user_or_anon as _client

_counter = itertools.count(1)


def _user(*, role="STAFF", team="CS", org=None, name=None, is_active=True, contact_phone=None) -> User:
    n = next(_counter)
    user = User(username=f"pp-{n}", password="x", role=role, team=team, name=name or f"user-{n}",
                partner_org_id=org.id if org else None, is_active=is_active, contact_phone=contact_phone)
    db_session.add(user)
    db_session.commit()
    return user


@pytest.fixture
def world(app):
    # 협력사 주문 담당은 협력사 직원이다(스펙 §16) — 영업 직원은 대조군(협력사 주문 몫 없음).
    sales = _user(team="SALES", name="영업김")
    org_a = PartnerOrg(name="가나가구")
    org_b = PartnerOrg(name="다라가구")
    db_session.add_all([org_a, org_b])
    db_session.commit()
    return {
        "sales": sales.id,
        "org_a": org_a.id,
        "org_b": org_b.id,
        "partner_a": _user(role="PARTNER", team=None, org=org_a, name="가나 직원",
                           contact_phone="010-1111-2222").id,
        "partner_a2": _user(role="PARTNER", team=None, org=org_a, name="가나 둘째",
                            contact_phone="010-3333-4444").id,
        "partner_b": _user(role="PARTNER", team=None, org=org_b).id,
        "staff": _user().id,
        "admin": _user(role="ADMIN", team=None).id,
    }


_PAYLOAD = {
    "customer_name": "홍길동",
    "customer_phone": "010-1234-5678",
    "address": "서울시 어딘가 1",
    "measured_on": "2026-10-07",
    "memo": "현관 좁음",
    "items": [{"product_name": "붙박이장", "width": "2400", "depth": "600", "height": "2300", "quantity": "1"}],
}


def _create(app, partner_id, payload=None):
    client = _client(app, db_session.get(User, partner_id))
    return client.post("/api/partner/orders", json=payload or _PAYLOAD)


class _FakeStorage:
    storage_type = "r2"

    def __init__(self):
        self.calls = []

    def upload_file(self, file, filename, folder):
        self.calls.append(folder)
        return {"success": True, "key": f"{folder}/20261008_abc_{filename}"}

    def get_file_type(self, filename):
        return "image" if filename.endswith(".jpg") else "file"


@pytest.fixture
def fake_storage(monkeypatch):
    storage = _FakeStorage()
    # 주문 · 도면 · AS 접수 파일이 모두 같은 가짜 저장소로 간다.
    partner_portal_paths.patch_all(monkeypatch, "get_storage", lambda: storage)
    partner_portal_paths.patch_all(monkeypatch, "schedule_order_attachment_thumbnail_generation", lambda *a, **k: None)
    return storage


def _upload(client, order_id, filename, kind):
    return client.post(
        f"/api/partner/orders/{order_id}/files",
        data={"kind": kind, "file": (io.BytesIO(b"x" * 10), filename)},
        content_type="multipart/form-data",
    )


class _LogoStorage:
    storage_type = "r2"

    def __init__(self):
        self.files = {}

    def upload_file(self, file, filename, folder):
        key = f"{folder}/20261008_x_{filename}"
        self.files[key] = file.read()
        return {"success": True, "key": key}

    def read_file_bytes(self, key):
        return self.files.get(key)


def _to_confirm(order_id, *, drawing_status="CONFIRMED"):
    from sqlalchemy.orm.attributes import flag_modified

    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["workflow"] = {"stage": "CONFIRM"}
    sd["drawing_status"] = drawing_status
    sd["drawing_current_files"] = [{"key": f"orders/{order_id}/drawing/final.pdf", "filename": "final.pdf"}]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.erp_stage_code = "CONFIRM"
    order.status = "CONFIRM"
    db_session.commit()


def _send_first_drawing(order_id):
    """저희 도면팀이 첫 도면을 보냄(TRANSFER 이력 1건) — 이 뒤로 협력사 정보 · 품목 · 파일 고치기가 닫힌다."""
    from sqlalchemy.orm.attributes import flag_modified

    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["drawing_transfer_history"] = list(sd.get("drawing_transfer_history") or []) + [
        {"action": "TRANSFER", "at": "2026-10-28T10:00:00", "files": 1}]
    sd["drawing_status"] = "TRANSFERRED"
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def hand_over(app, order_id):
    """협력사가 제작을 요청한 주문에 도면팀이 최종 도면을 올리고 [생산으로 넘기기]를 누른다. 누른 답을 돌려준다."""
    from sqlalchemy.orm.attributes import flag_modified

    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["drawing_transfer_history"] = list(sd.get("drawing_transfer_history") or []) + [
        {"action": "TRANSFER", "at": "2026-10-29T10:00:00", "transferred_at": "2026-10-29T10:00:00", "final_upload": True,
         "files": [dict(f) for f in sd["drawing_current_files"]], "files_count": len(sd["drawing_current_files"])}]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return _client(app, _user(team="DRAWING", name="도면정")).post(f"/api/orders/{order_id}/quest/approve", json={})


def _to_stage(order_id, stage):
    from sqlalchemy.orm.attributes import flag_modified

    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["workflow"] = {"stage": stage}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.erp_stage_code = stage
    order.status = stage
    db_session.commit()


@pytest.fixture
def logo_storage(monkeypatch):
    storage = _LogoStorage()
    monkeypatch.setattr(*partner_admin_paths.patch_target("get_storage"), lambda: storage)
    for reader in ("get_storage@orders", "get_storage@drawing"):
        monkeypatch.setattr(*partner_portal_paths.patch_target(reader), lambda: storage)
    return storage


@pytest.fixture
def quiet_push(monkeypatch):
    monkeypatch.setattr(*partner_portal_paths.patch_target("revision_push"), lambda *a, **k: None)


def moved_by(order_id: int, command: str) -> int:
    """이 주문을 그 이름의 일로 다음 단계에 보낸 기록의 수."""
    scope = hashlib.sha256(f"{command}:{order_id}".encode("utf-8")).hexdigest()
    return db_session.query(OrderMutationReceipt).filter_by(scope_hash=scope).count()
