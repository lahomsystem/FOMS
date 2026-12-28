"""휴대폰 화면의 틀(머리 줄 · 아래 탭 · 서랍)이 누구에게나 옛 틀과 글자까지 같은지 본다."""

from __future__ import annotations

import re
from typing import Any

import pytest
from flask import Flask, g, render_template

from db import db_session
from models import PartnerOrg, User

OLD = "partials/shared/erp_mobile_shell.html"
NEW = "frame/shell/phone_shell.html"

#: 새 묶음으로 옮긴 옛 파일. None 은 앞의 묶음에 함께 든 것.
MOVED: dict[str, str | None] = {
    "js/runtime/erp-mobile-shell.js": "dist/frame-phone-shell.js",
    "js/foms/kv-copy.js": "dist/frame-kv-copy.js",
    "js/foms/foms-write.js": "dist/frame-write.js",
    "js/foms/foms-qr-scan.js": "dist/frame-qr-scan.js",
    "js/foms/lightbox.js": "dist/frame-lightbox.js",
    "js/foms/voice-input.js": "dist/frame-voice-input.js",
    "js/foms/haptic.js": "dist/frame-haptic.js",
    "js/foms/bottom-nav-shell.js": "dist/frame-bottom-nav.js",
    "js/foms/alpine-store.js": "dist/frame-toast.js",
    "js/foms/attachment-preview-zoom.js": "dist/frame-preview-zoom.js",
    "js/foms/erp-attachment-preview-open.js": "dist/frame-preview-open.js",
    "css/components/foms-sync-badge.css": "dist/frame-badges.css",
    "css/components/foms-qr-scan.css": None,
}
#: 우리 파일을 싣는 줄. 버전 표시와 적힌 차례는 보지 않는다.
OUR_FILE = re.compile(r'<(?:script|link)\b[^>]*?(?:src|href)="/static/([^"?]+)[^"]*"[^>]*>(?:</script>)?')
#: 줄 안 스크립트의 글은 다르게 썼다. 하는 일은 tests/frontend/frame/early-tap.test.ts 가 견준다.
EARLY_TAP = re.compile(r'(<script data-foms-run-once="erp-mobile-early-tap">).*?(</script>)', re.S)
#: htmx 설정은 줄 안에 있다가 파일로 옮겼다. 하는 일은 tests/frontend/frame/tail-toast.test.ts 가 견준다.
HTMX_SETTINGS = re.compile(r'<script defer data-foms-run-once="htmx-config">.*?</script>', re.S)
BLANK_LINES = re.compile(r"\s*\n\s*")

PATHS = ["/erp/dashboard", "/erp/measurement", "/erp/drawing-workbench", "/erp/production", "/erp/shipment", "/erp/as",
         "/erp/construction/dashboard", "/erp/completion", "/erp/history", "/erp/dashboard?mine=1", "/erp/dashboard?tower_mine=1", "/"]
PEOPLE: dict[str, dict[str, Any]] = {
    "관리자": {"role": "ADMIN", "team": None},
    "영업": {"role": "STAFF", "team": "SALES"},
    "도면": {"role": "STAFF", "team": "DRAWING"},
    "생산": {"role": "STAFF", "team": "PRODUCTION"},
    "시공": {"role": "STAFF", "team": "CONSTRUCTION"},
    "AS 를 맡은 시공": {"role": "STAFF", "team": "CONSTRUCTION", "as_installer": True},
    "고객지원": {"role": "STAFF", "team": "CS"},
    "보기만": {"role": "VIEWER", "team": None},
    "줄을 다 숨긴 사람": {"role": "STAFF", "team": "CS", "menu_choice": {"add": [], "remove": ["dashboard", "measurement", "construction", "shipment"]}},
    "협력사": {"role": "PARTNER", "team": None},
}
#: 화면이 틀에 건네는 값.
PAGES: list[dict[str, Any]] = [
    {},
    {"mobile_shell_show_back": True, "mobile_shell_title": "주문 상세", "mobile_shell_more": True},
    {"mobile_shell_show_back": True, "mobile_shell_back_href": "/erp/as?a=1&b=2", "mobile_shell_show_mytasks": True},
    {"mobile_shell_mytasks_href": "/erp/as?mine=1", "erp_sub_nav_active": "settlement"},
]


def file_line(found: re.Match[str]) -> str:
    """싣는 파일 이름과, 화면을 갈아 끼워도 한 번만 도는지를 남긴다."""
    name = MOVED.get(found[1], found[1])
    if name is None:
        return ""
    once = " 한 번만" if "data-foms-run-once" in found[0] else ""
    late = " 나중에" if " defer" in found[0] or 'type="module"' in found[0] else ""
    return f"[{name}{once}{late}]"


def draw(template: str, **values: Any) -> str:
    """바꾸기로 한 곳만 같은 글로 맞추고 빈 줄을 뺀다."""
    html, early = EARLY_TAP.subn(r"\1\2", render_template(template, **values))
    assert early == 1
    html = HTMX_SETTINGS.sub("[dist/frame-htmx.js 한 번만 나중에]", html)
    return BLANK_LINES.sub("\n", OUR_FILE.sub(file_line, html))


def assert_same(**values: Any) -> str:
    """새 틀을 그린 글을 돌려준다."""
    new = draw(NEW, **values)
    assert new == draw(OLD, **values)
    return new


def sign_in(**who: Any) -> None:
    """이 요청을 보낸 사람을 정한다."""
    if who["role"] == "PARTNER":
        org = PartnerOrg(name="협력사 가")
        db_session.add(org)
        db_session.flush()
        who["partner_org_id"] = org.id
    user = User(username="shell-check", password="x", name="홍길동", is_active=True, **who)
    db_session.add(user)
    db_session.commit()
    g.current_user = user


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("who", PEOPLE)
def test_everyone_sees_the_same_shell(app: Flask, who: str, path: str) -> None:
    with app.test_request_context(path):
        sign_in(**PEOPLE[who])
        for page in PAGES:
            assert_same(flag_mobile_v2=True, **page)


@pytest.mark.parametrize("who", ["영업", "시공"])
@pytest.mark.parametrize("facts", [
    {"is_sales_freelancer": lambda: True},
    {"is_linked_installer": lambda: True},
    {"foms_visible_menu_ids": lambda: None, "policy_can": lambda _name: True},
    {"foms_visible_menu_ids": lambda: None, "policy_can": lambda _name: False},
    {"foms_visible_menu_ids": lambda: ["as", "history"]},
    {"foms_visible_menu_ids": lambda: []},
    {"partner_filter_current": lambda: "7", "partner_filter_off_for": lambda _user: False},
    {"flag_mobile_v2": False},
    {"flag_offline_sw": True},
    {"area_is_new": lambda _name: True},
    {"area_is_new": lambda _name: False},
], ids=["프리랜서", "시공비 받는 기사님", "메뉴 밖 · 권한 있음", "메뉴 밖 · 권한 없음", "아래 탭 후보 없음", "줄 없음", "협력사 거르기",
        "작은 부품 끔", "오프라인 켬", "새 구역", "옛 구역"])
def test_every_branch_is_the_same(app: Flask, who: str, facts: dict[str, Any]) -> None:
    with app.test_request_context("/erp/dashboard"):
        sign_in(**PEOPLE[who])
        assert_same(**{"flag_mobile_v2": True, **facts})


def test_cookie_marks_my_tasks(app: Flask) -> None:
    with app.test_request_context("/erp/dashboard", headers={"Cookie": "erp_mine_only=1"}):
        sign_in(**PEOPLE["영업"])
        assert 'data-foms-erp-no-shell\n      aria-label="내 작업만 보기"'.replace("      ", "") in assert_same()


def test_branches_really_show(app: Flask) -> None:
    """견준 화면에 갈래마다 다른 줄이 정말 나왔는지 본다."""
    with app.test_request_context("/erp/dashboard"):
        sign_in(**PEOPLE["시공"])
        html = assert_same(is_linked_installer=lambda: True, flag_mobile_v2=True, mobile_shell_more=True)
        freelancer = assert_same(is_sales_freelancer=lambda: True)
    for piece in ("휴무 신청", "내 시공비", "data-foms-more-open", "dist/frame-haptic.js"):
        assert piece in html, piece
    assert "내 수수료" in freelancer
    assert "dist/frame-haptic.js" not in assert_plain(app)


def assert_plain(app: Flask) -> str:
    """작은 부품을 끈 화면."""
    with app.test_request_context("/erp/dashboard"):
        g.current_user = None
        return assert_same(flag_mobile_v2=False)
