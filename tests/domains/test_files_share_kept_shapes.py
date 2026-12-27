"""파일 · 첨부 · 공유 링크의 새 코드가 남긴 것을 옛 코드도 그대로 읽을 수 있는지 본다.

같은 일을 옛 코드와 새 코드로 한 번씩 하고, 저장된 글자를 여기 적어 둔 글자와 견준다. 둘을 함께 바꿔도 빨개진다.
"""
from __future__ import annotations

import datetime
import hashlib
import importlib
import io
import re
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.core.cache import ATTACHMENT_DASHBOARD_FAMILIES
from foms.platform.area_switch import LOCAL_ENV as AREAS_ENV
from foms.services import audit_writer, kakao_alimtalk as ka
from foms.services.common import dashboard_cache
from foms.services.files import list_thumb
from foms.services.jobs import queue, tasks
from foms.services.order_draft_attachments import draft_attachment_folder
from foms.services.storage import StorageAdapter
from models import (
    AccessLog,
    DomainSideEffectOutbox,
    Order,
    OrderAttachment,
    OrderEvent,
    OrderShareSnapshot,
    OrderShareToken,
    SecurityLog,
    UploadDraft,
    UploadTicket,
)
from tests.support.db_fixture import db  # noqa: F401
from tests.support.files_paths import pause_target
from tests.support.kakao_alimtalk_stub import install_ata_stub
from tests.support.session_login import login_new_user

#: 이름마다 (옛 자리, 새 자리)
PLACES = {
    "ticket": ("foms.services.orders.upload_ticket", "foms.areas.attachments.service.upload_ticket"),
    "expiry": ("foms.services.upload_cleanup", "foms.areas.attachments.service.expiry"),
    "heic": ("foms.services.order_attachment_heic", "foms.areas.attachments.service.heic"),
    "part_thumb": ("foms.services.files.part_thumb", "foms.areas.files.service.part_thumb"),
    "part_schedule": ("foms.services.files.part_thumb_schedule", "foms.areas.files.service.part_thumb_schedule"),
    "list_schedule": ("foms.services.files.list_thumb_schedule", "foms.areas.files.service.list_thumb_schedule"),
    "handoff": ("foms.services.image_handoff", "foms.areas.files.service.handoff"),
    "token": ("foms.services.order_share", "foms.areas.share.service.token"),
    "token_read": ("foms.services.order_share", "foms.areas.share.queries.token"),
    "history": ("foms.services.order_share_history", "foms.areas.share.service.history"),
    "consult": ("foms.services.share_consult", "foms.areas.share.service.consult"),
    "bundle": ("foms.services.orders.share_bundle_send", "foms.areas.share.service.bundle_send"),
    "regional": ("foms.services.orders.regional_auto_share", "foms.areas.share.service.regional_auto_share"),
}
#: 저장소를 읽는 자리. 시험 중에는 모두 가짜로 바꾼다.
STORAGE_USERS = (
    "foms.services.storage", "foms.api.files.routes", "foms.api.files.order_routes", "foms.api.files.direct_upload",
    "foms.areas.files.routes.open", "foms.api.share",
)
SHARE_ENV = (
    "SOLAPI_TEMPLATE_SHARE_BOTH_ID_HAUD", "SOLAPI_TEMPLATE_SHARE_CONSULT_ID_HAUD", "SOLAPI_SENDER_PHONE_LAHOM",
    "SOLAPI_SENDER_FALLBACK_LAHOM", "SOLAPI_SENDER_FALLBACK_HAUD", "SOLAPI_PF_ID_LAHOM", "SOLAPI_TEMPLATE_SHARE_ID_LAHOM",
)
NOW = datetime.datetime(2026, 1, 5, 3, 0, 0)
HEX = "[0-9a-f]{32}"


class FakeStorage:
    """파일을 저장하지 않고, 지우려 하면 시험을 멈춘다. 저장 열쇠는 진짜 함수가 짓는다."""

    storage_type = "r2"
    generate_direct_upload_key = StorageAdapter.generate_direct_upload_key
    _get_content_type = StorageAdapter._get_content_type
    get_file_type = StorageAdapter.get_file_type

    def _generate_unique_filename(self, *args: Any) -> str:
        return StorageAdapter._generate_unique_filename(self, *args)

    def generate_presigned_put_url(self, key: str, *_args: Any, **_kwargs: Any) -> str:
        return f"https://storage.invalid/{key}"

    def get_download_url(self, key: str, *_args: Any, **_kwargs: Any) -> str:
        return f"https://storage.invalid/{key}"

    def read_file_bytes(self, _key: str) -> bytes:
        from PIL import Image

        out = io.BytesIO()
        Image.new("RGB", (30, 20), (200, 30, 30)).save(out, format="PNG")
        return out.getvalue()

    def object_exists(self, _key: str) -> bool:
        return True

    def delete_file(self, key: str) -> bool:
        raise AssertionError(f"시험에서 파일을 지우려 했다: {key}")


class FakeRedis:
    def __init__(self) -> None:
        self.keys: dict[str, int] = {}

    def set(self, key: str, _value: Any, ex: int, nx: bool = False) -> bool:
        if nx and key in self.keys:
            return False
        self.keys[key] = ex
        return True


@pytest.fixture(params=[0, 1], ids=["옛 코드", "새 코드"])
def code(request, app, monkeypatch):
    """옛 코드나 새 코드로 맞추고, 이름으로 그쪽 모듈을 꺼내는 함수를 준다."""
    monkeypatch.setenv(AREAS_ENV, "files,attachments,share" if request.param else "")
    for name in STORAGE_USERS:
        monkeypatch.setattr(importlib.import_module(name), "get_storage", FakeStorage)
    return lambda name: importlib.import_module(PLACES[name][request.param])


@pytest.fixture
def staff(client):
    return login_new_user(client, "kept-shape-staff")


@pytest.fixture
def order(db):  # noqa: F811 — 위에서 불러온 fixture 이름이다
    row = Order(
        received_date="2026-01-05", customer_name="홍길동", phone="010-0000-0000", address="서울시", product="붙박이장",
        status="RECEIVED", is_erp_order=True,
        structured_data={"parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}},
                         "items": [{"product_name": "붙박이장", "quantity": 1, "price": 100000}]},
    )
    db.add(row)
    db.commit()
    return row


@pytest.fixture
def frozen(monkeypatch):
    """보내는 때를 고정한다. 5초 묶음 번호는 200001 이다. 로그인 쿠키도 이 때로 찍히게 로그인보다 먼저 쓴다."""
    import time

    monkeypatch.setattr(time, "time", lambda: 1_000_007.0)


def _attach(order: Order, name: str = "a.png", category: str = "drawing", **more: Any) -> OrderAttachment:
    row = OrderAttachment(order_id=order.id, filename=name, file_type="image", category=category,
                          storage_key=f"orders/{order.id}/{category}/{name}", **more)
    db_session.add(row)
    db_session.commit()
    return row


def _share(code: Any, order: Order, kind: str = "drawing") -> tuple[int, str]:
    row, token = code("token").create_share_token(db_session, order.id, kind)
    db_session.commit()
    return row.id, token


def _outbox() -> list[tuple[str, str]]:
    return sorted((row.effect_type, row.dedupe_key) for row in db_session.query(DomainSideEffectOutbox))


def _events() -> list[str]:
    return [row.event_type for row in db_session.query(OrderEvent).order_by(OrderEvent.id)]


def _jobs() -> list[tuple[str, dict[str, Any]]]:
    """바깥 일 줄의 출처와 값. 공유 열쇠의 원문은 여기에 없어야 한다."""
    return [(row.source_domain, row.payload) for row in db_session.query(DomainSideEffectOutbox)]


def _audits() -> dict[str, SecurityLog]:
    return {row.action: row for row in db_session.query(SecurityLog) if row.action}


# ── 저장 열쇠의 꼴 ────────────────────────────────────────────────────────
@pytest.mark.parametrize(("category", "folder"), [
    ("drawing", "drawing"), ("as", "as"), ("construction", "construction"), ("production", "production"),
    ("measurement", "measurement"), ("모르는 분류", "attachments"),
])
def test_upload_ticket_key(code, category, folder):
    key = code("ticket")._derive_object_key(7, category, "도면 1.png")
    assert re.fullmatch(rf"orders/7/{folder}/{HEX}_1\.png", key), key


@pytest.mark.parametrize(("category", "folder"), [("drawing", "drawing"), ("measurement", "attachments")])
def test_direct_upload_key(code, client, staff, order, category, folder):
    answer = client.post("/api/upload/session", json={
        "filename": "plan.png", "size": 10, "folder": f"orders/{order.id}/attachments", "category": category})
    assert answer.status_code == 200, answer.get_json()
    assert re.fullmatch(rf"orders/{order.id}/{folder}/[\w.-]+\.png", answer.get_json()["key"]), answer.get_json()["key"]


def test_draft_folder_opens_only_for_its_owner(code, client, staff):
    assert draft_attachment_folder(staff, "가 a/b") == f"order-drafts/{staff}/_a_b"
    other = login_new_user(client, "kept-shape-other", role="STAFF")
    assert client.get(f"/api/files/view/order-drafts/{other}/x/a.png").status_code == 302
    assert client.get(f"/api/files/view/order-drafts/{staff}/x/a.png").status_code == 403


def test_small_picture_keys(code):
    part = code("part_thumb")
    digest = hashlib.sha1(b"orders/7/drawing/a.png").hexdigest()
    assert part.part_thumb_key("orders/7/drawing/a.png") == "orders/7/drawing/pthumb720_a.png.jpg"
    assert part.part_thumb_job_id("orders/7/drawing/a.png") == f"part_thumb720_{digest}"
    assert list_thumb.list_thumb_key("orders/7/drawing/a.png") == "orders/7/drawing/sthumb320_a.png.jpg"
    assert list_thumb.list_thumb_key("orders/7/drawing/a.png", 640) == "orders/7/drawing/sthumb640_a.png.jpg"
    for made in ("thumb_a.png", "pthumb720_a.png.jpg", "sthumb320_a.png.jpg", "sthumb640_a.png.jpg"):
        assert not part.is_part_thumb_source(f"orders/7/drawing/{made}"), made


# ── 공유 열쇠와 본 기록 ───────────────────────────────────────────────────
def test_share_token_row(code, order, monkeypatch):
    monkeypatch.delenv("FOMS_SHARE_TOKEN_DAYS", raising=False)
    share_id, token = _share(code, order, "estimate")
    row = db_session.get(OrderShareToken, share_id)
    assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert row.kind == "estimate" and row.revoked_at is None and row.view_count == 0
    assert row.expires_at.tzinfo is None
    left = row.expires_at - datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
    assert abs(left - datetime.timedelta(days=30)) < datetime.timedelta(minutes=5)
    code("token_read").record_view(row)
    code("token_read").revoke_token(row)
    db_session.commit()
    assert row.view_count == 1 and row.last_viewed_at.tzinfo is None and row.revoked_at.tzinfo is None


def test_seen_contract_row(code, order):
    share_id, _token = _share(code, order, "estimate")
    code("history").record_snapshot_view(
        db_session, db_session.get(OrderShareToken, share_id), {"v": 1, "items": [], "이름": "홍길동"}, source="live")
    db_session.commit()
    row = db_session.query(OrderShareSnapshot).one()
    assert row.content_hash == hashlib.sha256('{"items":[],"v":1,"이름":"홍길동"}'.encode()).hexdigest()
    assert (row.share_token_id, row.order_id, row.kind, row.source, row.view_count) == (
        share_id, order.id, "estimate", "live", 1)


def test_created_contract_link_keeps_version_one_copy(code, client, staff, order):
    answer = client.post(f"/api/share/create/{order.id}", json={"kind": "estimate"})
    assert answer.status_code == 200, answer.get_json()
    row = db_session.query(OrderShareToken).one()
    assert row.snapshot["snapshot_version"] == 1
    assert row.snapshot["items"][0]["product_name"] == "붙박이장"


@pytest.mark.parametrize(("model", "columns"), [
    (OrderShareToken, "id order_id kind token_hash created_by_user_id expires_at revoked_at created_at view_count "
                      "last_viewed_at snapshot"),
    (OrderShareSnapshot, "id share_token_id order_id kind content_hash snapshot source first_viewed_at last_viewed_at "
                         "view_count"),
    (OrderAttachment, "id order_id filename file_type category item_index item_id as_log_id sort_order as_kind file_size "
                      "storage_key thumbnail_key created_at user_id deleted_at deleted_by_user_id"),
    (UploadTicket, "id order_id category item_id item_index object_key filename file_type file_size state issued_by "
                   "row_version created_at expires_at"),
    (UploadDraft, "id order_id kind created_by_user_id state object_keys idempotency_key row_version created_at "
                  "expires_at"),
], ids=lambda value: getattr(value, "__tablename__", ""))
def test_columns_are_only_added(model, columns):
    assert set(columns.split()) <= set(model.__table__.columns.keys())


# ── 첨부: 주문 기록, 바깥 일, 감사, 캐시 ──────────────────────────────────
def test_attachment_life(code, client, staff, order, monkeypatch):
    folder = f"orders/{order.id}/attachments"
    emptied: list[set[str]] = []
    monkeypatch.setattr(dashboard_cache, "invalidate_dashboard_families", lambda *names: emptied.append(set(names)))
    key = f"{folder}/a.mp4"
    base = f"/api/{folder}"
    made = client.post(f"{base}/complete", json={"key": key, "filename": "a.mp4", "category": "measurement", "size": 10})
    assert made.status_code == 200, made.get_json()
    row = db_session.query(OrderAttachment).one()
    row.thumbnail_key = f"{folder}/thumb_a.jpg"
    db_session.commit()
    number = row.id
    one = f"{base}/{number}"
    assert client.patch(one, json={"item_index": 0}).status_code == 200
    assert client.delete(one).status_code == 200
    assert _outbox() == [("STORAGE_DELETE", f"attachment:{number}:{key}"),
                         ("STORAGE_DELETE", f"attachment:{number}:{folder}/thumb_a.jpg")]
    assert client.post(f"{one}/restore").status_code == 200

    assert _events() == ["ATTACHMENT_ADDED", "ATTACHMENT_META_UPDATED", "ATTACHMENT_DELETED", "ATTACHMENT_RESTORED"]
    payload = db_session.query(OrderEvent).filter_by(event_type="ATTACHMENT_ADDED").one().payload
    assert payload == {"attachment_id": number, "storage_key": key, "thumbnail_key": None, "filename": "a.mp4",
                       "category": "measurement"}
    audits = _audits()
    for name in ("FILE_UPLOADED", "FILE_DELETED", "FILE_RESTORED"):
        assert audits[name].target_type == "order"
        detail = audits[name].detail
        assert [detail[column] for column in ("attachment_id", "filename", "category", "storage_key")] == [
            number, "a.mp4", "measurement", key]
    families = {"orders", "measurement", "shipment", "construction", "production", "drawing"}
    assert emptied == [families] * 4
    assert ATTACHMENT_DASHBOARD_FAMILIES == families


def test_expired_uploads_leave_delete_jobs(code, order):
    ticket = UploadTicket(order_id=order.id, category="drawing", object_key=f"orders/{order.id}/drawing/t.png",
                          filename="t.png", file_type="image", expires_at=NOW - datetime.timedelta(hours=1))
    draft = UploadDraft(order_id=order.id, kind="as_cycle", object_keys=[f"orders/{order.id}/as/d.png"],
                        expires_at=NOW - datetime.timedelta(hours=1))
    db_session.add_all([ticket, draft])
    db_session.commit()
    expiry = code("expiry")
    expiry._claim_expired_tickets(db_session, now=NOW, limit=10, pg=False)
    expiry._claim_expired_drafts(db_session, now=NOW, limit=10, pg=False)
    db_session.commit()
    assert _outbox() == [("STORAGE_DELETE", f"upload_draft:{draft.id}:orders/{order.id}/as/d.png"),
                         ("STORAGE_DELETE", f"upload_ticket:{ticket.id}")]
    assert (ticket.state, draft.state) == ("EXPIRED", "CANCELLED")
    lock = getattr(expiry, "_UPLOAD_EXPIRY_LOCK_KEY", None) or f"foms:{expiry._SCAN_LOCK}"
    assert lock == "foms:upload_expiry_scan"


def test_upload_ticket_row(code, order):
    admin = SimpleNamespace(id=None, role="ADMIN", team="CS")
    row = code("ticket").issue_ticket(
        db_session, order_id=order.id, category="drawing", filename="a.png", file_size=10, user=admin, now=NOW)
    assert (row.category, row.file_type, row.file_size, row.state, row.row_version) == ("drawing", "image", 10, "ISSUED", 1)
    assert row.expires_at == NOW + datetime.timedelta(minutes=15)


def test_iphone_photo_leaves_delete_job(code, order, monkeypatch):
    row = _attach(order, "a.heic", "measurement")
    old_key, heic = row.storage_key, code("heic")
    monkeypatch.setattr(heic, "run_cpu", lambda *_args: b"jpeg")
    monkeypatch.setattr(heic, "_upload_jpeg", lambda *_args: f"orders/{order.id}/measurement/a.jpg")
    for name in ("foms.services.order_attachment_thumbnail", heic.__name__):
        monkeypatch.setattr(importlib.import_module(name), "schedule_order_attachment_thumbnail_generation",
                            lambda *_args: None, raising=False)
    heic.convert_order_attachment_heic(row.id, old_key, db=db_session, storage=FakeStorage())
    assert _outbox() == [("STORAGE_DELETE", f"attachment:{row.id}:{old_key}")]
    assert _events() == ["ATTACHMENT_META_UPDATED"]
    assert db_session.query(OrderEvent).one().payload == {
        "attachment_id": row.id, "storage_key": f"orders/{order.id}/measurement/a.jpg", "thumbnail_key": None,
        "filename": "a.jpg", "category": "measurement", "change": "heic_to_jpeg", "converted_from": old_key}


# ── 공유: 문자와 알림톡의 선점 줄, 기록, 감사 ─────────────────────────────
def test_share_sms(code, client, frozen, staff, order, monkeypatch):
    monkeypatch.setenv("SOLAPI_SENDER_PHONE", "0200000000")
    for name in SHARE_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(ka, "_solapi_send_text", lambda **_kwargs: "SMS-1")
    number = order.id
    share_id, token = _share(code, order)
    answer = client.post(f"/api/share/send-sms/{share_id}", json={"token": token})
    assert answer.status_code == 200, answer.get_json()
    assert _outbox() == [("SHARE_SMS", f"share_sms:{share_id}:200001")]
    assert _jobs() == [("ORDER_EVENT", {"share_id": share_id, "order_id": number, "sync_only": True})]
    assert _events() == ["SHARE_SMS"]
    payload = db_session.query(OrderEvent).one().payload
    assert {"share_id", "kind", "status", "sent_by"} <= set(payload) and payload["status"] == "sent"
    assert _audits()["SHARE_SMS_SENT"].target_type == "order"
    detail = _audits()["SHARE_SMS_SENT"].detail
    assert (detail["share_id"], detail["kind"], detail["sent"], detail["error"]) == (share_id, "drawing", True, None)


def test_share_alimtalk_with_consult_first(code, client, frozen, staff, order, monkeypatch):
    install_ata_stub(monkeypatch, ka, SHARE_ENV)
    monkeypatch.setenv("SOLAPI_TEMPLATE_SHARE_CONSULT_ID_HAUD", "TPL-CONSULT")
    number = order.id
    share_id, token = _share(code, order)
    answer = client.post(f"/api/share/send-alimtalk/{share_id}", json={"token": token})
    assert answer.status_code == 200, answer.get_json()
    assert _outbox() == [("SHARE_ALIMTALK", f"share_alimtalk:{share_id}:200001")]
    assert _jobs() == [("ORDER_EVENT", {"share_id": share_id, "order_id": number, "sync_only": True})]
    assert _events() == ["SHARE_ALIMTALK"]
    payload = db_session.query(OrderEvent).one().payload
    assert {"share_id", "kind", "status", "sent_by", "consult"} <= set(payload) and payload["status"] == "sent"
    assert set(payload["consult"]) >= {"docs", "split", "code_hash", "expires_at", "deliveries"}
    assert (payload["consult"]["docs"], payload["consult"]["deliveries"]) == ("drawing", 0)
    assert _audits()["SHARE_ALIMTALK_SENT"].target_type == "order"
    detail = _audits()["SHARE_ALIMTALK_SENT"].detail
    assert (detail["share_id"], detail["kind"], detail["sent"], detail["error"], detail["template"]) == (
        share_id, "drawing", True, None, "share_consult")


def test_bundle_alimtalk_without_login(code, order, monkeypatch, frozen):
    install_ata_stub(monkeypatch, ka, SHARE_ENV)
    monkeypatch.setenv("SOLAPI_TEMPLATE_SHARE_CONSULT_ID_HAUD", "TPL-CONSULT")
    number = order.id
    result = code("bundle").send_bundle_alimtalk(number, actor_user_id=None, trigger="drawing_transfer")
    assert result["ok"], result
    share_id = db_session.query(OrderShareToken).filter_by(kind="bundle").one().id
    assert _outbox() == [("SHARE_ALIMTALK", f"share_alimtalk:{share_id}:200001")]
    assert _jobs() == [("ORDER_EVENT", {"share_id": share_id, "order_id": number, "sync_only": True})]
    assert _events() == ["SHARE_ALIMTALK"]
    payload = db_session.query(OrderEvent).one().payload
    assert (payload["share_id"], payload["kind"], payload["status"], payload["auto"]) == (
        share_id, "bundle", "sent", {"trigger": "drawing_transfer"})
    assert (payload["consult"]["docs"], payload["consult"]["split"]) == ("both", False)
    assert payload["consult"]["message_id"] and "sent_by" in payload
    audits = _audits()
    for name in ("SHARE_LINK_CREATED", "SHARE_ALIMTALK_SENT"):
        assert (audits[name].target_type, audits[name].target_id) == ("order", number)
    assert audits["SHARE_LINK_CREATED"].detail["share_id"] == share_id
    detail = audits["SHARE_ALIMTALK_SENT"].detail
    assert (detail["share_id"], detail["kind"], detail["sent"], detail["template"]) == (
        share_id, "bundle", True, "share_consult")


def test_consult_record(code, monkeypatch):
    monkeypatch.delenv("FOMS_SHARE_TOKEN_DAYS", raising=False)
    record = code("consult").build_consult_record(order_id=7, code="ABC234", kind="bundle", split=True, now=NOW)
    assert re.fullmatch("[0-9a-f]{64}", record.pop("code_hash"))
    assert record == {"docs": "both", "split": True, "expires_at": "2026-02-04T03:00:00", "deliveries": 0}


def test_automatic_send_job(code, order):
    bundle = code("bundle")
    assert bundle.enqueue_auto_bundle_send(
        db_session, order, round=2, transfer_count=1, trigger="drawing_transfer", transfer_marker="표지")
    assert not bundle.enqueue_auto_bundle_send(
        db_session, order, round=2, transfer_count=1, trigger="drawing_transfer", transfer_marker="표지")
    db_session.commit()
    row = db_session.query(DomainSideEffectOutbox).one()
    assert (row.effect_type, row.dedupe_key) == ("REGIONAL_AUTO_SHARE", f"regional_auto_share:{order.id}:r2:표지")
    assert row.payload == {"order_id": order.id, "round": 2, "transfer_count": 1, "trigger": "drawing_transfer",
                           "transfer_marker": "표지"}
    assert _events() == ["REGIONAL_AUTO_SHARE_REQUEST"]
    regional = code("regional")
    assert (regional.EVENT_SHARE, regional.EVENT_ASK, regional.EVENT_ASK_CLOSED) == (
        "SHARE_ALIMTALK", "REGIONAL_SHARE_ASK", "REGIONAL_SHARE_ASK_CLOSED")


# ── 감사 기록 ─────────────────────────────────────────────────────────────
def test_link_audits(code, client, staff, order):
    number = order.id
    made = client.post(f"/api/share/create/{number}", json={"kind": "estimate"}).get_json()["data"]
    share_id = db_session.query(OrderShareToken).one().id
    assert client.get(made["url"]).status_code == 200
    seen = db_session.query(OrderShareSnapshot).one().id
    assert client.get(f"/api/share/history/{seen}/page").status_code == 200
    assert client.post(f"/api/share/revoke/{share_id}").status_code == 200
    audits = _audits()
    assert {"SHARE_LINK_CREATED", "SHARE_HISTORY_VIEWED", "SHARE_LINK_REVOKED"} <= set(audits)
    for name in ("SHARE_LINK_CREATED", "SHARE_HISTORY_VIEWED", "SHARE_LINK_REVOKED"):
        assert (audits[name].target_type, audits[name].target_id) == ("order", number)
        assert audits[name].detail["share_id"] == share_id


def test_file_audits(code, client, staff, order):
    number = order.id
    audit_writer.reset_dedupe_cache()
    key = _attach(order).storage_key
    share_id, token = _share(code, order)
    assert client.get(f"/api/files/view/{key}").status_code == 302
    assert client.get(f"/api/files/download/{key}").status_code == 302
    for tail in ("", "/drawings.zip", "/drawings-sheet.png"):
        answer = client.get(f"/s/{token}{tail}")
        assert answer.status_code == 200 and answer.data, tail
    rows = db_session.query(AccessLog).order_by(AccessLog.id).all()
    assert [(row.action, row.user_id, row.detail["storage_key"], row.detail["order_id"]) for row in rows] == [
        ("FILE_VIEW", staff, key, number), ("FILE_DOWNLOAD", staff, key, number),
        ("FILE_VIEW", None, f"share/{share_id}", number), ("FILE_DOWNLOAD", None, f"share/{share_id}", number),
        ("FILE_DOWNLOAD", None, f"share/{share_id}", number)]


# ── 대기열과 Redis ────────────────────────────────────────────────────────
def test_queue_jobs_keep_their_paths(code, monkeypatch):
    sent: list[str] = []
    redis = FakeRedis()
    monkeypatch.setattr(queue, "get_rq_queue", lambda: SimpleNamespace(
        connection=redis, enqueue=lambda path, *_args, **_kwargs: sent.append(path)))
    for name in ("list_schedule", "part_schedule"):
        monkeypatch.setattr(*pause_target(code(name)), 0.0)
    code("list_schedule").schedule_list_thumb("orders/7/drawing/a.png")
    code("list_schedule").schedule_list_thumb("orders/7/drawing/a.png", 640)
    code("part_schedule").schedule_part_thumb("orders/7/drawing/a.png")
    code("heic").schedule_order_attachment_heic_conversion(1, "orders/7/as/a.heic")
    queue.enqueue_thumbnail_generation(1, "orders/7/as/a.png")
    queue.enqueue_channeltalk_inbound(1)
    home = "foms.services.jobs.tasks."
    assert sent == [home + name for name in (
        "create_list_thumb_for_key", "create_list_thumb_for_key", "create_part_thumb_for_key", "convert_heic_attachment",
        "create_thumbnail_for_attachment", "process_channeltalk_inbound")]
    assert all(callable(getattr(tasks, path.removeprefix(home))) for path in sent)
    digest = hashlib.sha1(b"orders/7/drawing/a.png").hexdigest()
    assert set(redis.keys) == {f"foms:list_thumb_{digest}:lock", f"foms:list_thumb640_{digest}:lock",
                               f"foms:part_thumb720_{digest}:lock"}


def test_picture_handoff_key(code, monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(code("handoff"), "_client", lambda: redis)
    token = code("handoff").put_image(7, b"png")
    assert redis.keys == {f"foms:image_handoff:7:{token}": 600}
    assert re.fullmatch(r"[\w-]{32}", token)
