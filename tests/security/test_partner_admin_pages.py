"""협력사 관리 화면: 없는 협력사 · 로고 · 기록 · 양식 정보의 기본값. 옛 코드와 새 코드가 똑같이 지킨다."""
from __future__ import annotations

import io

import pytest

from db import db_session
from models import PartnerOrg, SecurityLog, User
from tests.security.partner_fixtures import _client, logo_storage, world  # noqa: F401 — pytest fixture 재노출

MISSING = 987654


@pytest.fixture
def admin(app, world):  # noqa: F811 — pytest fixture
    return _client(app, db_session.get(User, world["admin"]))


def _logs(action: str) -> list[SecurityLog]:
    db_session.expire_all()
    return [row for row in db_session.query(SecurityLog).order_by(SecurityLog.id) if row.action == action]


def _send_logo(client, org_id, filename="logo.png", data=b"\x89PNG-logo"):
    return client.post(f"/admin/partners/{org_id}/logo", data={"logo": (io.BytesIO(data), filename)},
                       content_type="multipart/form-data", follow_redirects=True)


@pytest.mark.parametrize("page", ["price-list", "statement-profile", "logo"])
def test_unknown_partner_is_404(admin, page):
    assert admin.get(f"/admin/partners/{MISSING}/{page}").status_code == 404


@pytest.mark.parametrize(("page", "address"), [("price-list", "price-lists"), ("statement-profile", "statement-profile")])
def test_known_partner_page_points_at_its_own_address(admin, world, page, address):  # noqa: F811 — pytest fixture
    got = admin.get(f"/admin/partners/{world['org_a']}/{page}")
    html = got.get_data(as_text=True)
    assert got.status_code == 200 and "가나가구" in html
    assert f"/api/admin/partners/{world['org_a']}/{address}" in html


def test_logo_is_private_and_missing_logo_is_404(admin, world, logo_storage):  # noqa: F811 — pytest fixture
    url = f"/admin/partners/{world['org_a']}/logo"
    assert admin.get(url).status_code == 404
    assert "로고를 바꿨습니다." in _send_logo(admin, world["org_a"]).get_data(as_text=True)
    got = admin.get(url)
    assert got.status_code == 200 and got.data == b"\x89PNG-logo" and got.mimetype == "image/png"
    assert got.headers["Cache-Control"] == "private, no-store"


def test_logo_for_unknown_partner_says_so(admin, logo_storage):  # noqa: F811 — pytest fixture
    assert "협력사를 찾을 수 없습니다." in _send_logo(admin, MISSING).get_data(as_text=True)
    assert logo_storage.files == {}


def test_changes_are_logged_with_who_did_it(admin, world, logo_storage):  # noqa: F811 — pytest fixture
    _send_logo(admin, world["org_a"])
    admin.post(f"/admin/partners/{world['org_a']}/toggle")
    logo, = _logs("PARTNER_ORG_LOGO_CHANGED")
    off, = _logs("PARTNER_ORG_TOGGLED")
    assert logo.user_id == off.user_id == world["admin"]
    assert logo.message == "협력사 로고 변경: 가나가구" and off.message == "협력사 끔: 가나가구"
    assert off.detail == {"is_active": False} and logo.detail is None
    assert db_session.get(PartnerOrg, world["org_a"]).is_active is False


def test_refused_logo_leaves_no_log(admin, world, logo_storage):  # noqa: F811 — pytest fixture
    _send_logo(admin, world["org_a"], "logo.exe")
    assert _logs("PARTNER_ORG_LOGO_CHANGED") == [] and logo_storage.files == {}


def test_empty_profile_fields_fall_back_to_defaults(admin, world):  # noqa: F811 — pytest fixture
    url = f"/api/admin/partners/{world['org_a']}/statement-profile"
    first = admin.get(url).get_json()["data"]["supplier"]
    assert first["doc_prefix"] == "HD" and first["pay_deadline"] and first["tax_notice"]
    saved = admin.post(url, json={"version": 0, "supplier": {"name": "가짜공급", "doc_prefix": ""}, "receiver": {}})
    assert saved.status_code == 200
    again = admin.get(url).get_json()["data"]["supplier"]
    assert again == {**first, "name": "가짜공급"}


def test_first_profile_save_works_without_a_version_but_the_next_one_does_not(admin, world):  # noqa: F811 — pytest fixture
    url = f"/api/admin/partners/{world['org_a']}/statement-profile"
    body = {"supplier": {"name": "가짜공급"}, "receiver": {}}
    assert admin.post(url, json=body).status_code == 200
    assert admin.post(url, json=body).status_code == 409
