"""AS 첨부 사진 · 도면 나누기(ASKIND-01) 계약 — 설계서 2026-12-17-as-attachment-kind_SPEC.md.

- ``parse_as_kind`` 는 분류가 'as' 이고 값이 'drawing' 일 때만 'drawing', 그 밖은 None(사진).
- 폼 올리기가 ``as_kind`` 를 저장하고, PATCH 가 사진 ↔ 도면을 바꾼다(AS 첨부만 · 권한 있는 사람만).
- 기사님 폰 상세는 도면으로 올린 첨부를 'AS 도면' 칸 맨 앞으로 옮긴다.
"""
from __future__ import annotations

import datetime
import io
from types import SimpleNamespace

from db import db_session
from foms.services.construction.as_installer_detail import build_installer_detail
from models import OrderAttachment
from tests.domains.test_as_log_attachments import _as_order, _login_user
from tests.support.attachments_paths import parse_as_kind


def _add_attachment(order_id: int, *, category: str = "as", as_kind=None, name: str = "a.jpg") -> OrderAttachment:
    att = OrderAttachment(order_id=order_id, filename=name, file_type="image", category=category,
                          as_kind=as_kind, file_size=1, storage_key=f"orders/{order_id}/attachments/{name}")
    db_session.add(att)
    db_session.commit()
    return att


def test_parse_as_kind() -> None:
    assert parse_as_kind("drawing", "as") == "drawing"
    assert parse_as_kind(" Drawing ", "as") == "drawing"
    assert parse_as_kind("photo", "as") is None
    assert parse_as_kind(None, "as") is None
    assert parse_as_kind("drawing", "measurement") is None  # 분류가 as 가 아니면 뜻이 없다


def test_form_upload_saves_as_kind(client) -> None:
    _login_user(client, "askind-admin")
    order = _as_order()
    saved = {}
    for label, form_kind in (("dw", "drawing"), ("ph", None)):
        data = {"file": (io.BytesIO(b"fake-image-bytes"), f"{label}.jpg"), "category": "as"}
        if form_kind:
            data["as_kind"] = form_kind
        resp = client.post(f"/api/orders/{order.id}/attachments", data=data, content_type="multipart/form-data")
        assert resp.status_code == 200, resp.get_data(as_text=True)
        body = resp.get_json()["attachment"]
        saved[label] = (body["as_kind"], db_session.get(OrderAttachment, body["id"]).as_kind)
    assert saved["dw"] == ("drawing", "drawing")
    assert saved["ph"] == (None, None)


def test_patch_as_kind_toggles_and_validates(client) -> None:
    _login_user(client, "askind-admin-patch")
    order = _as_order()
    att = _add_attachment(order.id)
    url = f"/api/orders/{order.id}/attachments/{att.id}"

    resp = client.patch(url, json={"as_kind": "drawing"})
    assert resp.status_code == 200 and resp.get_json()["attachment"]["as_kind"] == "drawing"
    assert db_session.get(OrderAttachment, att.id).as_kind == "drawing"

    resp = client.patch(url, json={"as_kind": None})
    assert resp.status_code == 200 and resp.get_json()["attachment"]["as_kind"] is None

    assert client.patch(url, json={"as_kind": "weird"}).status_code == 400
    # 기존 item_index 동작은 그대로
    assert client.patch(url, json={"item_index": 0}).get_json()["attachment"]["item_index"] == 0


def test_patch_as_kind_rejects_non_as_attachment(client) -> None:
    _login_user(client, "askind-admin-nonas")
    order = _as_order()
    att = _add_attachment(order.id, category="measurement", name="m.jpg")
    resp = client.patch(f"/api/orders/{order.id}/attachments/{att.id}", json={"as_kind": "drawing"})
    assert resp.status_code == 400
    assert db_session.get(OrderAttachment, att.id).as_kind is None


def test_patch_as_kind_denied_for_stranger(client) -> None:
    _login_user(client, "askind-stranger", role="STAFF", team="CONSTRUCTION", name="남남")
    order = _as_order()
    att = _add_attachment(order.id)
    resp = client.patch(f"/api/orders/{order.id}/attachments/{att.id}", json={"as_kind": "drawing"})
    assert resp.status_code == 403
    assert db_session.get(OrderAttachment, att.id).as_kind is None


def test_patch_as_kind_allowed_for_office_cs_on_others_attachment(client) -> None:
    """사무실 CS 직원은 남이 올린 AS 첨부도 사진 ↔ 도면을 바꾼다(제품 연결 바꾸기는 옛 규칙 그대로)."""
    _login_user(client, "askind-office-cs", role="STAFF", team="CS", name="사무")
    order = _as_order()
    att = _add_attachment(order.id)
    url = f"/api/orders/{order.id}/attachments/{att.id}"
    assert client.patch(url, json={"as_kind": "drawing"}).status_code == 200
    assert db_session.get(OrderAttachment, att.id).as_kind == "drawing"
    assert client.patch(url, json={"as_kind": "drawing", "item_index": 0}).status_code == 403


def test_phone_detail_moves_office_drawing_to_as_drawing_tab() -> None:
    photo = SimpleNamespace(storage_key="orders/1/attachments/p.jpg", thumbnail_key=None, file_type="image",
                            filename="p.jpg", category="as", as_log_id=None, as_kind=None)
    drawing = SimpleNamespace(storage_key="orders/1/attachments/d.jpg", thumbnail_key=None, file_type="image",
                              filename="d.jpg", category="as", as_log_id=None, as_kind="drawing")
    order = SimpleNamespace(id=1, structured_data={}, customer_name="홍길동", as_completed_date=None)
    d = build_installer_detail(order, SimpleNamespace(name="김대수", username="ds"),
                               datetime.date(2026, 12, 17), [photo, drawing])
    tabs = {t["key"]: t for t in d["tabs"]}
    assert tabs["cust"]["label"] == "AS 사진" and tabs["cust"]["count"] == 1
    assert tabs["asdw"]["count"] == 1
    assert d["asdw"]["items"][0]["cap"] == "사무실이 올린 AS 도면"
    assert d["asdw"]["items"][0]["href"].endswith("d.jpg")
    assert [i["name"] for i in d["photos"]["cust"]["items"]] == ["p.jpg"]
    assert d["photos"]["cust"]["src"].startswith("접수 때 올린 사진")
    assert d["first_tab"] == "asdw"
