"""협력사 관리 화면: 없는 협력사 · 로고 · 기록 · 양식 정보의 기본값. 옛 코드와 새 코드가 똑같이 지킨다."""
from __future__ import annotations

import html
import io
from pathlib import Path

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


def _post(client, address: str, **form) -> str:
    """보내고 돌아온 화면의 글."""
    got = client.post(address, data=form, follow_redirects=True)
    assert got.status_code == 200
    db_session.expire_all()
    return html.unescape(got.get_data(as_text=True))


def test_partner_is_turned_off_and_on_again(admin, world):  # noqa: F811 — pytest fixture
    address = f"/admin/partners/{world['org_a']}/toggle"
    assert "'가나가구'을(를) 껐습니다." in _post(admin, address)
    assert db_session.get(PartnerOrg, world["org_a"]).is_active is False
    assert db_session.get(PartnerOrg, world["org_b"]).is_active is True
    assert "'가나가구'을(를) 켰습니다." in _post(admin, address)
    assert db_session.get(PartnerOrg, world["org_a"]).is_active is True


def test_partner_account_is_turned_off_and_on_again(admin, world):  # noqa: F811 — pytest fixture
    name = db_session.get(User, world["partner_a"]).username
    address = f"/admin/partners/users/{world['partner_a']}/toggle"
    assert f"계정 '{name}'을(를) 껐습니다." in _post(admin, address)
    assert db_session.get(User, world["partner_a"]).is_active is False
    assert db_session.get(User, world["partner_a2"]).is_active is True
    assert f"계정 '{name}'을(를) 켰습니다." in _post(admin, address)
    assert db_session.get(User, world["partner_a"]).is_active is True
    log_off, log_on = _logs("PARTNER_USER_TOGGLED")
    assert log_off.detail == {"is_active": False} and log_on.detail == {"is_active": True}


def test_same_partner_name_is_refused(admin, world):  # noqa: F811 — pytest fixture
    page = _post(admin, "/admin/partners", name="  가나가구 ", biz_reg_no="000-00-00000")
    assert "같은 이름의 협력사가 이미 있습니다." in page and "만들었습니다" not in page
    kept, = db_session.query(PartnerOrg).filter(PartnerOrg.name == "가나가구")
    assert kept.id == world["org_a"] and kept.biz_reg_no is None
    assert db_session.query(PartnerOrg).count() == 2 and _logs("PARTNER_ORG_CREATED") == []


def test_same_account_id_is_refused(admin, world):  # noqa: F811 — pytest fixture
    """아이디는 협력사가 달라도, 우리 직원이 쓰는 것이어도 겹치면 안 된다."""
    before = db_session.query(User).count()
    for user_id in (world["partner_a"], world["staff"]):
        name = db_session.get(User, user_id).username
        page = _post(admin, f"/admin/partners/{world['org_b']}/users", username=f" {name} ", name="새 직원",
                     password="Strong-Pass-2026!", contact_phone="010-5555-6666")
        assert "이미 사용 중인 아이디입니다." in page and "만들었습니다" not in page
        assert db_session.query(User).filter(User.username == name).one().id == user_id
    assert db_session.query(User).count() == before and _logs("PARTNER_USER_CREATED") == []


def test_new_account_is_saved_for_that_partner(admin, world):  # noqa: F811 — pytest fixture
    """위 시험의 짝: 겹치지 않는 아이디면 같은 값으로 만들어진다."""
    page = _post(admin, f"/admin/partners/{world['org_b']}/users", username="new-partner-user", name="새 직원",
                 password="Strong-Pass-2026!", contact_phone="010-5555-6666")
    assert "계정 'new-partner-user'을(를) 만들었습니다." in page
    made = db_session.query(User).filter(User.username == "new-partner-user").one()
    assert (made.partner_org_id, made.role, made.is_active) == (world["org_b"], "PARTNER", True)


def test_nothing_asks_for_partner_names_by_order():
    """옮기지 않고 뺀 ``load_partner_org_names`` 를 부르는 코드가 없다. 옛 파일의 정의 한 줄만 남아 있다."""
    root = Path(__file__).resolve().parents[2]
    lines = [line.strip() for folder in ("foms", "scripts") for path in sorted((root / folder).rglob("*.py"))
             for line in path.read_text(encoding="utf-8").splitlines() if "load_partner_org_names" in line]
    assert all(line.startswith("def ") for line in lines)
