"""기사님 폰에서 휴무 신청으로 들어가는 길 — 메뉴 한 줄 · 첫 화면 단추 · 신청 창 스크립트가 실제 화면에 실린다.

판정 목표 #24 빈틈(메뉴 줄이 빠지거나 스크립트가 안 실려도 합격)을 막고, 12-18 사장님 '첫 화면 단추도 넣기'
(시안 2026-12-17-installer-dayoff_mockup.html 258줄)를 잰다. 도우미는 test_item_construction_screens.py 것을 쓴다.
"""
from __future__ import annotations

from tests.domains.test_item_construction_screens import (  # noqa: F401 — _env 는 autouse fixture
    URL,
    _PHONE,
    _PHONE_UA,
    _cookies,
    _env,
    _login,
)
from tests.support import dayoff_paths


def _home(client, monkeypatch, team: str, role: str = "STAFF") -> str:
    user = _login(client, role=role, team=team)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    _cookies(client, _PHONE)
    res = client.get(URL, headers=_PHONE_UA)
    assert res.status_code == 200
    return res.get_data(as_text=True)


def test_기사님_폰에_메뉴_줄_첫_화면_단추_신청_창_스크립트가_모두_실린다(client, monkeypatch) -> None:
    html = _home(client, monkeypatch, "CONSTRUCTION")
    assert html.count("data-foms-dayoff-open") == 2  # 메뉴 한 줄 + 첫 화면 단추
    assert "fld-listlink--dayoff" in html and "휴무 신청<span class=\"fdo-home-cnt\" data-foms-dayoff-wait hidden>" in html
    assert dayoff_paths.SHEET_SCRIPT in html and dayoff_paths.MINE_SCRIPT in html
    assert dayoff_paths.WORKER_CSS in html


def test_시공팀이_아니면_휴무_신청_길이_없다(client, monkeypatch) -> None:
    html = _home(client, monkeypatch, "CS", role="ADMIN")
    assert "data-foms-dayoff-open" not in html and "fld-listlink--dayoff" not in html
