"""설치 시공비 설정 — 기사님 줄 '로그인 계정' 칸(2026-12-21 사장님: 기사님 폰에 정산 탭이 안 보임).

폰의 '내 시공비' 메뉴는 설정에서 계정이 이어진 기사님만 본다. 설정 화면이 이을 계정을 고를 수 있게
``GET /settings`` 가 사용 중인 시공팀 계정만 ``accounts`` 로 내려 준다.
"""
from __future__ import annotations

from db import db_session
from foms.services.installer_pay.settings_phone import worker_account_choices
from tests.domains.test_auth_finance import _login, _make_user

URL = "/api/installer-pay"


def test_settings_lists_active_construction_accounts_only(app):
    accounting = _make_user("STAFF", "ACCOUNTING")
    installer = _make_user("STAFF", "CONSTRUCTION")
    lower = _make_user("STAFF", " construction ")
    off = _make_user("STAFF", "CONSTRUCTION")
    off.is_active = False
    sales = _make_user("STAFF", "SALES")
    db_session.commit()
    keep, drop = {installer.id, lower.id}, {off.id, sales.id, accounting.id}
    client = app.test_client()
    _login(client, accounting)

    got = client.get(f"{URL}/settings").get_json()["data"]

    ids = {a["id"] for a in got["accounts"]}
    assert keep <= ids
    assert not ids & drop
    assert all(set(a) == {"id", "name", "username"} for a in got["accounts"])


def test_choices_are_sorted_by_name(app):
    for _ in range(3):
        _make_user("STAFF", "CONSTRUCTION")
    names = [a["name"] for a in worker_account_choices(db_session)]
    assert names == sorted(names)


def test_picked_account_is_saved_on_worker(app):
    accounting = _make_user("STAFF", "ACCOUNTING")
    installer_id = _make_user("STAFF", "CONSTRUCTION").id
    client = app.test_client()
    _login(client, accounting)
    settings = {"workers": [{"name": "가가", "aliases": [], "tax_type": "NONE", "user_id": installer_id}]}

    resp = client.put(f"{URL}/settings", json={"base_version": 0, "settings": settings})

    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["data"]["settings"]["workers"][0]["user_id"] == installer_id
