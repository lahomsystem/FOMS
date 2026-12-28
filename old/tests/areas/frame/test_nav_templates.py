"""메뉴 템플릿: 옛 것과 새 것이 역할 · 팀 · 화면마다 같은 글자를 내는가.

스크립트 줄, 줄 안 꾸밈(style), 누름(onclick)만 빼고 견준다.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import product
from pathlib import Path
from typing import Any

import pytest
from flask import g, render_template, render_template_string

from foms.core.access import ROLES, TEAMS
from models import User

#: 옛 파일 → 새 파일. 혼자 그릴 수 있는 것들.
ALONE = {
    "layout_nav": "top",
    "erp_sub_nav": "sub",
    "foms_tablet_rail": "tablet_rail",
    "foms_side_tab": "side_tab",
}
#: 휴대폰 틀이 먼저 정해 준 값을 받아 그리는 것들.
IN_PHONE_SHELL = {"erp_mobile_menu_drawer": "phone_drawer", "erp_mobile_bottom_nav": "phone_tabs"}
SHELL = Path(__file__).parents[3] / "templates/partials/shared/erp_mobile_shell.html"
SHELL_END = "{% include 'partials/shared/foms_app_shell.html' %}"

PATHS = ("/erp/dashboard", "/erp/measurement", "/erp/construction/dashboard", "/wdcalculator", "/")
ACTIVE = ("dashboard", "production", "history")
SIDE_ITEMS = [{"id": "a", "label": "대시보드", "icon": "fas fa-layer-group", "href": "/erp/dashboard", "active": True},
              {"id": "b", "label": "실측", "icon": "fas fa-ruler-combined", "href": "/erp/measurement", "active": False}]
FREELANCER_LINES = [{"id": key, "label": label, "name": label, "icon": "fas fa-circle", "href": href, "url": href}
                    for key, label, href in (
                        ("dashboard", "대시보드", "/erp/dashboard"), ("drawing", "도면", "/erp/drawing-workbench"),
                        ("wdcalculator", "견적", "/wdcalculator"), ("naver_history", "수집 내역", "/admin/naver"),
                        ("my_commission", "내 수수료", "/my/commission"))]

DROPPED = (
    re.compile(r"<!--.*?-->", re.S),
    re.compile(r"<script\b.*?</script>", re.S),
    re.compile(r'\s(?:style|onclick)="[^"]*"'),
    re.compile(r"\sdata-foms-mine-only\b"),
)


def _plain(html: str) -> str:
    for pattern in DROPPED:
        html = pattern.sub("", html)
    html = re.sub(r"\s+", " ", html)
    return re.sub(r"\s*([<>])\s*", r"\1", html).strip()


def _people() -> Iterator[User | None]:
    yield None
    for n, (role, team, partner) in enumerate(product(ROLES, [*TEAMS, None], [None, 3])):
        yield User(id=n + 1, username=f"m{n}", name="홍길동", role=role, team=team, is_active=True,
                   partner_org_id=partner)


def _both(name: str, new: str, values: dict[str, Any]) -> tuple[str, str]:
    """같은 요청 안에서 옛 것과 새 것을 그린다."""
    old_path, new_path = f"partials/shared/{name}.html", f"frame/nav/{new}.html"
    if name not in IN_PHONE_SHELL:
        return render_template(old_path, **values), render_template(new_path, **values)
    shell = SHELL.read_text(encoding="utf-8")
    assert SHELL_END in shell
    old, fresh = (render_template_string(shell.replace(SHELL_END, "{% include '" + path + "' %}"), **values)
                  for path in (old_path, new_path))
    return old, fresh


def _check(app: Any, user: User | None, path: str, values: dict[str, Any]) -> dict[str, str]:
    """모든 메뉴를 견주고, 새 것이 그린 글을 돌려준다."""
    drawn: dict[str, str] = {}
    with app.test_request_context(path):
        if user is not None:
            g.current_user = user
        for name, new in {**ALONE, **IN_PHONE_SHELL}.items():
            old, fresh = _both(name, new, values)
            who = (getattr(user, "role", None), getattr(user, "team", None),
                   getattr(user, "partner_org_id", None), path, new)
            assert _plain(fresh) == _plain(old), who
            drawn[new] = _plain(fresh)
    return drawn


@pytest.mark.parametrize("phone", [False, True], ids=["pc", "phone"])
@pytest.mark.parametrize("path", PATHS)
def test_same_for_every_role_and_team(app: Any, path: str, phone: bool) -> None:
    values = {"erp_mobile_v2_enabled": phone, "side_items": SIDE_ITEMS}
    seen: set[str] = set()
    for user in _people():
        seen.add(_check(app, user, path, values)["sub"])
    assert len(seen) > 3  # 사람마다 메뉴가 실제로 갈렸는지 본다.


@pytest.mark.parametrize("active", ACTIVE)
@pytest.mark.parametrize("team", ["SALES", "PRODUCTION", "CONSTRUCTION"])
def test_same_with_lit_line_and_extras(app: Any, monkeypatch: pytest.MonkeyPatch, team: str, active: str) -> None:
    """켜진 줄, 분홍 칸, 내 시공비, 남의 계정으로 들어온 관리자."""
    for name in ("graft_cell_slot", "is_linked_installer", "brain_nav_allowed"):
        monkeypatch.setitem(app.jinja_env.globals, name, lambda *args: True)
    other = User(id=99, username="u99", name="김철수", role="STAFF", team="SALES", is_active=True)
    values = {"erp_mobile_v2_enabled": True, "erp_sub_nav_active": active, "side_items": SIDE_ITEMS}
    for role, extra in product(ROLES, [{"impersonating_from_id": 5}, {"admin_switch_users": [other]}]):
        user = User(id=1, username="a", name="이영희", role=role, team=team, is_active=True)
        _check(app, user, "/erp/dashboard", {**values, **extra})


@pytest.mark.parametrize("phone", [False, True], ids=["pc", "phone"])
@pytest.mark.parametrize("path", ["/erp/dashboard", "/wdcalculator", "/my/commission"])
def test_same_for_a_freelancer(app: Any, monkeypatch: pytest.MonkeyPatch, path: str, phone: bool) -> None:
    monkeypatch.setitem(app.jinja_env.globals, "is_sales_freelancer", lambda: True)
    monkeypatch.setitem(app.jinja_env.globals, "freelancer_nav_items", lambda: FREELANCER_LINES)
    user = User(id=1, username="f", name="홍길동", role="STAFF", team="SALES", is_active=True)
    drawn = _check(app, user, path, {"erp_mobile_v2_enabled": phone, "side_items": SIDE_ITEMS})
    assert "내 수수료" in drawn["sub"]
    assert "내 수수료" in drawn["phone_drawer"]


def test_new_templates_hold_nothing_inline(app: Any) -> None:
    """새 템플릿이 그린 글에는 줄 안 스크립트 · 꾸밈 · 누름이 없고, 내 일만 보기 단추는 표를 달고 있다."""
    user = User(id=1, username="a", name="홍길동", role="ADMIN", team="SALES", is_active=True)
    with app.test_request_context("/erp/dashboard"):
        g.current_user = user
        for name, new in {**ALONE, **IN_PHONE_SHELL}.items():
            old, fresh = _both(name, new, {"erp_mobile_v2_enabled": True, "side_items": SIDE_ITEMS})
            assert not re.search(r"\s(style|onclick)=", fresh), new
            assert fresh.count("data-foms-mine-only") == old.count('onclick="toggleGlobalMineOnly'), new
