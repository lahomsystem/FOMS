"""AS 담당 기사님 폰 AS 탭 화면(시안 mobile-as-installer-tab.html 10판) — 화면 쪽 계약.

- AS 담당 기사님이 폰으로 ``/erp/as`` 를 열면 새 화면만 나오고 사무실용 카드(재접수 단추)는 안 나온다.
- 상세 조각은 고객 이름과 완결 · 미결 단추를 그리고, AS 담당이 아닌 시공팀에게는 403 이다.
- 새 템플릿에는 인라인 style 이 없다.
"""
from __future__ import annotations

import pathlib

import pytest

from foms.web.cs import as_installer_page
from tests.domains.test_as_installer_verdict_api import _login_installer, _open_as

ROOT = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture
def phone(monkeypatch):
    monkeypatch.setattr(as_installer_page, "resolve_shell_variant_cached", lambda _uid: "v2")
    monkeypatch.setattr(as_installer_page, "is_mobile_v2_shell", lambda _v: True)


def test_as_installer_phone_gets_new_screen_only(client, phone) -> None:
    _open_as(client)
    _login_installer(client)
    resp = client.get("/erp/as")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "data-asi-root" in html
    assert "재접수" not in html
    assert "as-installer-board.js" in html


def test_wide_cookie_keeps_office_screen(client, phone) -> None:
    _login_installer(client)
    client.set_cookie("foms_vw", "wide")
    html = client.get("/erp/as").get_data(as_text=True)
    assert "data-asi-root" not in html


def test_detail_fragment_shows_customer_and_verdict_buttons(client, phone) -> None:
    oid = _open_as(client)
    _login_installer(client)
    resp = client.get(f"/erp/as/installer-detail/{oid}")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200, html[:500]
    assert f'data-asi-order="{oid}"' in html
    assert 'data-asi-verdict="ok"' in html and 'data-asi-verdict="ng"' in html
    assert "AS 도면" in html and "고객 AS 사진" in html


def test_plain_construction_member_cannot_open_detail(client) -> None:
    """AS 담당이 아닌 시공팀은 AS 탭 문(앞단 막기 302)이나 이 라우트(403)에서 막힌다."""
    oid = _open_as(client)
    _login_installer(client, as_installer=False)
    resp = client.get(f"/erp/as/installer-detail/{oid}")
    assert resp.status_code in (302, 403)
    assert "data-asi-verdict" not in resp.get_data(as_text=True)


@pytest.mark.parametrize("rel", ["templates/cs/partials/as_installer_body.html",
                                 "templates/cs/partials/as_installer_detail.html", "templates/cs/as_installer.html"])
def test_new_templates_have_no_inline_style(rel: str) -> None:
    assert "style=" not in (ROOT / rel).read_text(encoding="utf-8")
