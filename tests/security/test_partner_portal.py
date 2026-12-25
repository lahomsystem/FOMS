"""PARTNER-02: 협력사 화면 · 협력사 관리 · 고객 메시지 차단 계약.

스펙 docs/specs/2026-10-08-partner-portal_SPEC.md §5 · §6 · §10 (2단계).
각 차단 테스트에는 같은 조건의 우리 주문(음성 대조군)을 함께 둔다.
"""
from __future__ import annotations

import io

import pytest

from db import db_session
from foms.services import kakao_alimtalk as ka
from foms.services import order_share as osvc
from foms.services.order_attachment_permissions import can_delete_order_attachment
from models import Order, OrderAssignment, OrderAttachment, PartnerOrg, User
from tests.security.partner_fixtures import (  # noqa: F401 — pytest fixture 재노출
    _PAYLOAD,
    _FakeStorage,
    _client,
    _create,
    _send_first_drawing,
    _upload,
    _user,
    fake_storage,
    world,
)


# --------------------------------------------------------------------------
# 주문 등록
# --------------------------------------------------------------------------
def test_partner_order_lands_in_drawing_with_partner_manager(app, world):
    """저장하면 바로 도면 단계 — 도면팀이 곧바로 작업한다(사용자 2026-10-28)."""
    resp = _create(app, world["partner_a"])
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True, body
    order = db_session.get(Order, body["data"]["order_id"])
    sd = order.structured_data
    assert order.partner_org_id == world["org_a"]
    assert sd["source"] == "PARTNER"
    assert sd["parties"]["orderer"]["name"] == "가나가구"
    assert order.erp_stage_code == "DRAWING" and order.status == "DRAWING"
    assert order.erp_owner_team_code == "DRAWING"
    assert order.measurement_completed is True
    # 우리 실측 일정표에 섞이지 않게 실측일은 schedule 에 넣지 않는다.
    assert not (sd.get("schedule") or {}).get("measurement")
    assert sd["partner_intake"]["measured_on"] == "2026-10-07"
    assert sd["partner_intake"]["submitted_by_name"] == "가나 직원"
    # 담당은 주문을 올린 협력사 직원이다(스펙 §16). 이름엔 회사명 꼬리, 연락처는 계정 연락처.
    owners = db_session.query(OrderAssignment).filter(OrderAssignment.order_id == order.id).all()
    assert [(a.domain, a.user_id) for a in owners] == [("SALES", world["partner_a"])]
    assert sd["parties"]["manager"] == {
        "name": "가나 직원 (가나가구)", "phone": "010-1111-2222",
        "partner_user_id": world["partner_a"], "partner_user_name": "가나 직원",
    }
    assert order.manager_name == "가나 직원 (가나가구)"
    assert not any(q.get("stage") == "MEASURE" for q in sd.get("quests") or [])


def test_partner_order_without_phone_has_no_manager_phone(app, world):
    # 연락처 없는 옛 계정도 등록은 된다 — 도면 담당 연락처만 비어 나간다(관리 화면에서 넣으면 채워진다).
    user = db_session.get(User, world["partner_a"])
    user.contact_phone = None
    db_session.commit()
    resp = _create(app, world["partner_a"])
    assert resp.status_code == 200
    order = db_session.get(Order, resp.get_json()["data"]["order_id"])
    assert "phone" not in order.structured_data["parties"]["manager"]


def test_partner_order_requires_fields(app, world):
    resp = _create(app, world["partner_a"], {**_PAYLOAD, "items": [{"product_name": ""}]})
    assert resp.status_code == 400 and "품목" in resp.get_json()["error"]


def test_staff_cannot_use_partner_api_or_pages(app, world):
    client = _client(app, db_session.get(User, world["staff"]))
    assert client.post("/api/partner/orders", json=_PAYLOAD).status_code == 403
    assert client.get("/partner").status_code == 403


# --------------------------------------------------------------------------
# 목록 · 상세 범위
# --------------------------------------------------------------------------
def test_partner_sees_only_own_orders(app, world):
    own = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    other = _create(app, world["partner_b"], {**_PAYLOAD, "customer_name": "다른고객"}).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    html = client.get("/partner").get_data(as_text=True)
    assert "홍길동" in html and "다른고객" not in html
    assert client.get(f"/partner/orders/{own}").status_code == 200
    assert client.get(f"/partner/orders/{other}").status_code == 404


# --------------------------------------------------------------------------
# 파일 올리기
# --------------------------------------------------------------------------
def test_partner_upload_goes_to_partner_folders(app, world, fake_storage):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert _upload(client, order_id, "site.jpg", "photo").status_code == 200
    assert _upload(client, order_id, "draft.pdf", "draft").status_code == 200
    rows = db_session.query(OrderAttachment).filter(OrderAttachment.order_id == order_id).order_by(OrderAttachment.id).all()
    assert [(r.category, r.storage_key.split("/")[2]) for r in rows] == [
        ("measurement", "partner_measurement"), ("drawing", "partner_draft"),
    ]
    assert _upload(client, order_id, "bad.exe", "draft").status_code == 400
    assert _upload(client, order_id, "x.pdf", "photo").status_code == 400  # 사진 칸에 pdf


def test_partner_upload_accepts_real_phone_photo_and_video_size(app, world, fake_storage):
    """휴대폰 사진(수 MB) · 동영상도 받는다 — 2026-10-29 운영 사고: 1 MiB 기본 본문 캡에 걸려 전부 413."""
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    for name, size in (("61519.jpg", 4 * 1024 * 1024), ("site.mp4", 30 * 1024 * 1024)):
        resp = client.post(
            f"/api/partner/orders/{order_id}/files",
            data={"kind": "photo", "file": (io.BytesIO(b"x" * size), name)},
            content_type="multipart/form-data",
        )
        assert resp.status_code == 200, (name, resp.status_code, resp.get_json())


def test_partner_heic_photo_is_saved_as_jpeg_and_broken_heic_is_refused(app, world, fake_storage):
    """아이폰 원본(HEIC)은 JPEG 로 바꿔 받는다(2026-11-04 업로드 점검) — 예전에는 "올릴 수 없는 파일 형식" 400."""
    import pillow_heif
    from PIL import Image

    buf = io.BytesIO()
    pillow_heif.from_pillow(Image.new("RGB", (64, 48), (200, 30, 30))).save(buf, quality=80)
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    resp = client.post(f"/api/partner/orders/{order_id}/files", content_type="multipart/form-data",
                       data={"kind": "photo", "file": (io.BytesIO(buf.getvalue()), "IMG_0001.HEIC")})
    assert resp.status_code == 200, resp.get_json()
    row = db_session.get(OrderAttachment, resp.get_json()["data"]["attachment_id"])
    assert row.filename == "IMG_0001.jpg" and row.file_type == "image" and row.storage_key.endswith("IMG_0001.jpg")
    broken = client.post(f"/api/partner/orders/{order_id}/files", content_type="multipart/form-data",
                         data={"kind": "photo", "file": (io.BytesIO(b"not heic" * 10), "x.heic")})
    assert broken.status_code == 400 and "HEIC" in broken.get_json()["error"]
    # 우리 화면과 같은 줄이기 규격(긴 변 1920px) — 큰 HEIC 도 1920 으로, 작은 것은 그대로
    from foms.services.files.heic_convert import heic_to_jpeg
    big = io.BytesIO()
    pillow_heif.from_pillow(Image.new("RGB", (3000, 2000), (10, 120, 200))).save(big, quality=60)
    assert Image.open(io.BytesIO(heic_to_jpeg(big.getvalue()))).size == (1920, 1280)
    assert Image.open(io.BytesIO(heic_to_jpeg(buf.getvalue()))).size == (64, 48)
    # 협력사 화면은 우리 직원 화면과 같은 사진 줄이기(compressImageFile)를 싣는다
    page = client.get("/partner/orders/new").get_data(as_text=True)
    assert "js/runtime/upload-progress.js" in page
    assert "dist/partner-portal-new-order.js" in page or "js/partner/partner-upload-shrink.js" in page


def test_partner_cannot_upload_to_other_or_started_orders(app, world, fake_storage):
    other = _create(app, world["partner_b"]).get_json()["data"]["order_id"]
    own = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert _upload(client, other, "a.jpg", "photo").status_code == 404
    assert _upload(client, own, "a.jpg", "photo").status_code != 409  # 도면 단계라도 저희 첫 도면 전이면 연다
    fake_storage.calls.clear()
    _send_first_drawing(own)
    assert _upload(client, own, "a.jpg", "photo").status_code == 409
    assert fake_storage.calls == []


def test_partner_originals_only_admin_can_delete(app, world):
    order = Order(received_date="2026-10-08", customer_name="c", phone="0", address="a", product="p")
    db_session.add(order)
    db_session.commit()
    # 둘 다 같은 직원이 올린 것으로 둔다 — 올린 사람 규칙보다 원본 보존이 먼저인지 본다.
    original = OrderAttachment(order_id=order.id, filename="d.pdf", file_type="file", category="drawing",
                               file_size=1, storage_key=f"orders/{order.id}/partner_draft/d.pdf",
                               user_id=world["staff"])
    ours = OrderAttachment(order_id=order.id, filename="o.jpg", file_type="image", category="measurement",
                           file_size=1, storage_key=f"orders/{order.id}/attachments/o.jpg",
                           user_id=world["staff"])
    db_session.add_all([original, ours])
    db_session.commit()
    staff = db_session.get(User, world["staff"])
    admin = db_session.get(User, world["admin"])
    assert can_delete_order_attachment(staff, order, original) is False
    assert can_delete_order_attachment(admin, order, original) is True
    assert can_delete_order_attachment(staff, order, ours) is True  # 대조군: 올린 사람은 우리 첨부를 지운다


# --------------------------------------------------------------------------
# 고객 메시지 차단
# --------------------------------------------------------------------------
def test_alimtalk_eligibility_blocks_partner_orders_only(app, world):
    partner_order = db_session.get(Order, _create(app, world["partner_a"]).get_json()["data"]["order_id"])
    assert ka._ineligible_reason(partner_order, partner_order.structured_data) == ka.PARTNER_ORDER_REASON
    assert ka.draft_ineligible_reason({"source": "PARTNER"}) == ka.PARTNER_ORDER_REASON
    ours = Order(received_date="2026-10-08", customer_name="c", phone="0", address="a", product="p",
                 structured_data={"parties": {"orderer": {"name": "하우드"}}})
    db_session.add(ours)
    db_session.commit()
    assert ka._ineligible_reason(ours, ours.structured_data) != ka.PARTNER_ORDER_REASON
    assert ka.PARTNER_ORDER_REASON not in ka._RETRYABLE_SEND_ERRORS


@pytest.mark.parametrize("path", ["send-sms", "send-alimtalk"])
def test_share_sends_refuse_partner_orders(app, world, path, monkeypatch):
    sent = []
    monkeypatch.setattr(ka, "_solapi_send", lambda **k: sent.append(k) or "X")
    monkeypatch.setattr(ka, "_solapi_send_text", lambda **k: sent.append(k) or "X")
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    row, token = osvc.create_share_token(db_session, order_id, "drawing")
    db_session.commit()
    client = _client(app, db_session.get(User, world["staff"]))
    resp = client.post(f"/api/share/{path}/{row.id}", json={"token": token})
    assert resp.status_code == 409
    assert resp.get_json()["error"] == ka.PARTNER_ORDER_REASON
    assert sent == []


def test_share_create_hides_customer_phone_for_partner_orders(app, world):
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    client = _client(app, db_session.get(User, world["staff"]))
    resp = client.post(f"/api/share/create/{order_id}", json={"kind": "drawing"})
    data = resp.get_json()["data"]
    assert resp.status_code == 200 and data["url"]
    assert data["to_phone"] == "" and data["sms_text"] == ""


# --------------------------------------------------------------------------
# 협력사 관리 화면
# --------------------------------------------------------------------------
def test_admin_creates_partner_and_account(app, world):
    client = _client(app, db_session.get(User, world["admin"]))
    resp = client.post("/admin/partners", data={"name": "마바가구"})
    assert resp.status_code == 302
    org_id = db_session.query(PartnerOrg.id).filter(PartnerOrg.name == "마바가구").scalar()
    resp = client.post(f"/admin/partners/{org_id}/users",
                       data={"username": "maba1", "name": "마바", "password": "Strong-pass-2026!",
                             "contact_phone": "01055556666"})
    assert resp.status_code == 302
    user = db_session.query(User).filter(User.username == "maba1").one()
    assert user.role == "PARTNER" and user.partner_org_id == org_id and user.team is None
    assert user.contact_phone == "010-5555-6666"
    page = client.get("/admin/partners").get_data(as_text=True)
    assert "마바가구" in page and "maba1" in page


def test_admin_partner_account_requires_phone(app, world):
    client = _client(app, db_session.get(User, world["admin"]))
    client.post(f"/admin/partners/{world['org_a']}/users",
                data={"username": "nophone", "name": "번호없음", "password": "Strong-pass-2026!"})
    assert db_session.query(User).filter(User.username == "nophone").count() == 0


def test_generic_user_edit_refuses_partner_accounts(app, world):
    client = _client(app, db_session.get(User, world["admin"]))
    resp = client.get(f"/admin/users/edit/{world['partner_a']}")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/admin/partners")


def test_non_admin_cannot_manage_partners(app, world):
    client = _client(app, db_session.get(User, world["staff"]))
    client.post("/admin/partners", data={"name": "몰래"})
    assert db_session.query(PartnerOrg).filter(PartnerOrg.name == "몰래").count() == 0


# --------------------------------------------------------------------------
# 직원 화면 표식
# --------------------------------------------------------------------------
def test_staff_list_marks_partner_orders_only(app, world):
    _create(app, world["partner_a"])
    ours = Order(received_date="2026-10-08", customer_name="우리고객", phone="010-0000-0000", address="a",
                 product="p", structured_data={"parties": {"orderer": {"name": "하우드"}}})
    db_session.add(ours)
    db_session.commit()
    client = _client(app, db_session.get(User, world["staff"]))
    html = client.get("/").get_data(as_text=True)
    assert "우리고객" in html and "홍길동" in html
    assert html.count('class="foms-partner-mark"') == 1
    assert "협력사 · 가나가구" in html


def test_admin_counts_skip_deleted(app, world):
    from tests.support.partner_admin_paths import list_partner_orgs_with_users

    keep = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    gone = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    order = db_session.get(Order, gone)
    order.status = "DELETED"
    order.deleted_at = "2026-10-08 12:00:00"
    db_session.commit()
    row = next(r for r in list_partner_orgs_with_users(db_session) if r["org"].id == world["org_a"])
    assert keep and row["order_count"] == 1
