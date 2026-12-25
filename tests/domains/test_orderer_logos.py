"""발주사 로고 — 기본 목록 · 판정 순서 · API 권한 · 그림 길 · 업로드 검사 · 도면 마법사 연결."""
from __future__ import annotations

from tests.support import ship_setup_paths
import io
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.drawing_wizard_defaults import _resolve_logo, build_wizard_defaults
from tests.support import ship_setup_paths as svc
from models import SystemSetting, User

API = "/api/erp/orderer-logos"
XHR = {"X-Requested-With": "XMLHttpRequest"}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


class _FakeStorage:
    def __init__(self):
        self.files: dict[str, bytes] = {}

    def upload_file(self, file, filename, folder):
        key = f"{folder}/{len(self.files)}-{filename}"
        self.files[key] = file.read()
        return {"success": True, "key": key}

    def read_file_bytes(self, key):
        return self.files.get(key)


@pytest.fixture()
def storage(monkeypatch):
    fake = _FakeStorage()
    monkeypatch.setattr(*ship_setup_paths.patch_target("get_storage"), lambda: fake)
    db_session.query(SystemSetting).filter_by(setting_key=svc.ORDERER_LOGOS_KEY).delete()
    db_session.commit()
    return fake


def _file(name="a.png", data=PNG):
    return (io.BytesIO(data), name)


def _post(client, url, **fields):
    return client.post(url, data=fields, headers=XHR, content_type="multipart/form-data")


# --------------------------------------------------------------------------- #
# 기본 목록 · 판정
# --------------------------------------------------------------------------- #
def test_seed_three_builtin_entries():
    entries = svc.load_entries(None)
    assert [(e["id"], e["name"], e["builtin"]) for e in entries] == [
        ("benissimo", "베니시모", "benissimo-logo.png"),
        ("areon", "최진호", "areon-logo.png"),
        ("isaac", "아이작", "isaac-logo.png"),
    ]
    for e in entries:
        assert svc.read_logo_image(None, e) is not None


def test_resolve_orderer_beats_manager_and_longest_name_first():
    entries = svc.load_entries(None) + [{"id": "osan", "name": "베니시모 오산", "storage_key": "k"}]
    assert svc.resolve_orderer_logo_id(entries, "베니시모 오산점", []) == "osan"
    assert svc.resolve_orderer_logo_id(entries, "베니시모 광주점", ["아이작"]) == "benissimo"
    assert svc.resolve_orderer_logo_id(entries, "", ["김 최진호 실장"]) == "areon"
    assert svc.resolve_orderer_logo_id(entries, "다른곳", ["김성일"]) is None
    assert svc.resolve_orderer_logo_id([{"id": "x", "name": "  ", "storage_key": "k"}], "아무거나", ["아무거나"]) is None


def test_resolve_logo_order_orderer_manager_lahom_haud():
    assert _resolve_logo("라홈 이영업", "베니시모 오산점") == "orderer:benissimo"
    assert _resolve_logo("", "", manager_names=["아이작 대표"]) == "orderer:isaac"
    assert _resolve_logo("라홈 이영업", "") == "lahom"
    assert _resolve_logo("김성일", "") == "haud"


def _order(**kw):
    return SimpleNamespace(erp_construction_date=None, manager_name=None, partner_org_id=None, **kw)


def test_defaults_use_registered_orderer_and_manager_names_list():
    user = SimpleNamespace(name="최상용")
    sd = {"parties": {"orderer": {"name": "베니시모 오산점"}, "manager": {"name": "라홈 이영업"}}}
    assert build_wizard_defaults(_order(), sd, user)["logo"] == "orderer:benissimo"
    sd = {"parties": {"manager": {"name": "김성일", "names": ["아이작 실장"]}}}
    assert build_wizard_defaults(_order(), sd, user)["logo"] == "orderer:isaac"


def test_partner_order_keeps_partner_logo(monkeypatch):
    monkeypatch.setattr("foms.services.drawing_wizard_defaults.partner_logo_mode", lambda order: "partner")
    sd = {"parties": {"orderer": {"name": "베니시모"}}}
    assert build_wizard_defaults(_order(), sd, SimpleNamespace(name="x"))["logo"] == "partner"


# --------------------------------------------------------------------------- #
# API
# --------------------------------------------------------------------------- #
def test_list_returns_seed_and_image_endpoint_serves_builtin(auth_client, storage):
    body = auth_client.get(API).get_json()
    assert body["success"] and [i["id"] for i in body["data"]["items"]] == ["benissimo", "areon", "isaac"]
    img = auth_client.get(f"{API}/areon/image")
    assert img.status_code == 200 and img.mimetype == "image/png"
    assert "private" in img.headers["Cache-Control"]
    assert auth_client.get(f"{API}/nope/image").status_code == 404


def test_add_rename_swap_delete_roundtrip(auth_client, storage):
    added = _post(auth_client, API, name="  새  발주사 ", file=_file("n.png")).get_json()
    new = [i for i in added["data"]["items"] if i["name"] == "새 발주사"][0]
    assert len(added["data"]["items"]) == 4
    first = auth_client.get(f"{API}/{new['id']}/image")
    assert first.status_code == 200 and first.data == PNG
    renamed = _post(auth_client, f"{API}/{new['id']}", name="바뀐이름").get_json()
    assert "바뀐이름" in [i["name"] for i in renamed["data"]["items"]]
    _post(auth_client, f"{API}/{new['id']}", file=_file("m.webp", b"RIFFxxxx"))
    assert auth_client.get(f"{API}/{new['id']}/image").data == b"RIFFxxxx"
    # 기본 줄 그림을 바꾸면 builtin 이 빠진다
    _post(auth_client, f"{API}/benissimo", file=_file("b.jpg", b"jpg!"))
    assert auth_client.get(f"{API}/benissimo/image").data == b"jpg!"
    gone = auth_client.delete(API + f"/{new['id']}", headers=XHR).get_json()
    assert new["id"] not in [i["id"] for i in gone["data"]["items"]]
    assert auth_client.delete(API + "/zzz", headers=XHR).status_code == 404


@pytest.mark.parametrize("fields,message", [
    (dict(name="", file="png"), "이름"),
    (dict(name="가나", file="gif"), "png · jpg · webp"),
    (dict(name="가나", file="big"), "2MB"),
    (dict(name="베니시모", file="png"), "같은 이름"),
    (dict(name="가나", file="none"), "그림을 골라"),
])
def test_upload_validation_messages(auth_client, storage, fields, message):
    file = {"png": _file(), "gif": _file("a.gif"), "big": _file("a.png", b"0" * (2 * 1024 * 1024 + 1)), "none": None}[fields["file"]]
    data = {"name": fields["name"]}
    if file is not None:
        data["file"] = file
    res = auth_client.post(API, data=data, headers=XHR, content_type="multipart/form-data")
    assert res.status_code == 400 and message in res.get_json()["error"]
    assert len(svc.load_entries(db_session)) == 3


def test_write_requires_shipment_reference_policy(app, storage):
    if not db_session.query(User).filter_by(username="logo_sales").first():
        db_session.add(User(username="logo_sales", password=generate_password_hash("pw"), role="STAFF",
                            name="영업", team="SALES"))
        db_session.commit()
    client = app.test_client()
    client.post("/login", data={"username": "logo_sales", "password": "pw"}, follow_redirects=True)
    assert client.get(API).status_code == 200
    res = _post(client, API, name="가나", file=_file())
    assert res.status_code in (401, 403) and res.get_json()["success"] is False
    assert client.delete(API + "/areon", headers=XHR).status_code in (401, 403)
    assert len(svc.load_entries(db_session)) == 3


def test_settings_page_has_orderer_logo_tab(auth_client, storage):
    html = auth_client.get("/erp/shipment-settings").get_data(as_text=True)
    assert "발주사 로고" in html and 'id="orderer-logos-root"' in html
    assert "js/shipment/orderer-logos.js" in html
    assert "영업 담당자 이름에 이 이름이 들어 있으면 도면에 이 로고가 들어갑니다." in html
