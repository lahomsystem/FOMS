"""모바일 홈의 휴무 신청 줄: 처리할 수 있는 사람에게만 나오고, 옛 줄과 같은 글에 새 묶음을 한 번 싣는지 본다."""

from __future__ import annotations

import itertools
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[3]
PAGES = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
OLD = PAGES.get_template("shipment/partials/dayoff_admin_home_bar.html")
NEW = PAGES.get_template("dayoff/admin_bar.html")


def _bar(template, **page: object) -> str:
    return template.render(asset_url=lambda path: f"/static/{path}", **page)


def test_스위치를_켜면_옛_자리에서_새_줄을_그린다() -> None:
    admin = _user("ADMIN", None)

    assert _bar(OLD, area_is_new=lambda name: name == "dayoff", current_user=admin).strip() == _bar(NEW, current_user=admin).strip()


def _user(role: str | None, team: str | None) -> SimpleNamespace:
    return SimpleNamespace(role=role, team=team)


@pytest.mark.parametrize(
    ("role", "team", "is_shown"),
    [
        ("ADMIN", None, True),
        ("manager", "CS", True),
        ("STAFF", "SHIPMENT", True),
        ("staff", "shipment", True),
        ("STAFF", "CS", False),
        ("STAFF", None, False),
        ("VIEWER", "SHIPMENT", False),
        (None, "SHIPMENT", False),
    ],
)
def test_처리할_수_있는_사람에게만_나온다(role: str | None, team: str | None, is_shown: bool) -> None:
    assert ("data-fdo-admin-bar" in _bar(NEW, current_user=_user(role, team))) is is_shown


@pytest.mark.parametrize("page", [{}, {"current_user": None}])
def test_로그인하지_않았으면_나오지_않는다(page: dict[str, object]) -> None:
    assert _bar(NEW, **page).strip() == ""


@pytest.mark.parametrize("flag", ["is_construction_team", "shipment_freelancer_view"])
def test_시공팀과_프리랜서_화면에는_나오지_않는다(flag: str) -> None:
    assert _bar(NEW, current_user=_user("ADMIN", None), **{flag: True}).strip() == ""


def test_새_묶음을_문서마다_한_번만_싣는다() -> None:
    html = _bar(NEW, current_user=_user("ADMIN", None))

    assert re.findall(r"<(?:link|script)[^>]*>", html) == [
        '<link rel="stylesheet" href="/static/dist/dayoff-admin.css">',
        '<script data-foms-run-once type="module" src="/static/dist/dayoff-admin.js">',
    ]


def test_싣는_줄을_빼면_누구에게나_옛_줄과_같다() -> None:
    def without_assets(html: str) -> str:
        return re.sub(r"<link[^>]*>|<script[^>]*></script>\n?", "", html).strip()

    people = itertools.product(["ADMIN", "MANAGER", "STAFF", "VIEWER", ""], ["SHIPMENT", "CS", None], [True, False], [True, False])
    for role, team, is_construction, is_freelancer in people:
        page = {"current_user": _user(role, team), "is_construction_team": is_construction, "shipment_freelancer_view": is_freelancer}
        assert without_assets(_bar(NEW, **page)) == without_assets(_bar(OLD, area_is_new=lambda name: False, **page)), (role, team, is_construction, is_freelancer)


@pytest.mark.parametrize("sheet", ["admin.css", "worker.css"])
def test_시공_첫_화면의_모양은_두_묶음에_모두_들어_있다(sheet: str) -> None:
    """관리자는 홈이나 출고에서 받은 CSS 로 시공 첫 화면을 본다. 한쪽에서만 빠지면 단추가 작아진다."""
    folder = Path("frontend/dayoff")

    assert "@import './construction-home.css';" in (folder / sheet).read_text(encoding="utf-8")
    home = (folder / "construction-home.css").read_text(encoding="utf-8")
    for look in (".erp-construction-mobile-v2 a.fld-listlink {", ".erp-construction-mobile-v2 a.fld-paycard {"):
        assert look in home
