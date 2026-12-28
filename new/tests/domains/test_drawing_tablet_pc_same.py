"""도면팀 태블릿 = PC 화면 — 표식 ``dw-pc-same`` · 대상 판정 · CSS 물러남(설계서 2026-12-19 §12).

잠그는 것:
  1. ``is_drawing_team_member`` 진리표(관리자는 거짓) · ``can_set_sheet_factory`` 동작 그대로 · 겸직 팀 차이.
  2. 스위치 ``FOMS_DRAWING_TABLET_PC`` 켬 + 코호트 + coarse 쿠키: 도면팀 · 관리자는 바깥 칸에 표식이 붙고 갤러리가 빠진다.
     영업(음성 대조) · 스위치 꺼짐은 갤러리가 그대로 나온다.
  3. 태블릿 CSS 네 파일(+ 위 메뉴 숨김 브리지)의 숨김 · 보정 규칙이 모두 ``:not(:has(.dw-pc-same))`` 아래 있다.
"""

from __future__ import annotations

import itertools
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.orders import order_mutation_policy
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory, is_drawing_team_member
from models import Order, User
from tests.support.drawing_workbench_paths import tablet_pc_same

ROOT = Path(__file__).resolve().parents[2]
CSS = ROOT / "static" / "css" / "foundation"
GUARD = ":not(:has(.dw-pc-same))"
_seq = itertools.count(1)
SHELL = {"X-FOMS-ERP-SHELL": "1"}


def _u(**kw):
    base = dict(role="STAFF", team="DRAWING", is_active=True, partner_org_id=None)
    base.update(kw)
    return SimpleNamespace(**base)


# --- 1. 술어 -----------------------------------------------------------------


@pytest.mark.parametrize(
    "user, expected",
    [
        (_u(), True),
        (_u(role="MANAGER"), True),
        (_u(role="ADMIN", team="CS"), False),  # 관리자는 이 술어에서 거짓(관리자는 호출부가 따로 더한다)
        (_u(team="SALES"), False),
        (_u(team="PRODUCTION", role="MANAGER"), False),
        (_u(role="VIEWER"), False),
        (_u(partner_org_id=7), False),
        (_u(is_active=False), False),
        (None, False),
    ],
)
def test_is_drawing_team_member_truth_table(user, expected):
    assert is_drawing_team_member(user) is expected


@pytest.mark.parametrize(
    "user, expected",
    [
        (_u(), True),
        (_u(role="ADMIN", team="CS"), True),
        (_u(role="ADMIN", team="CS", is_active=False), False),
        (_u(role="ADMIN", team="CS", partner_org_id=3), False),
        (_u(team="SALES"), False),
        (_u(role="VIEWER"), False),
        (None, False),
    ],
)
def test_can_set_sheet_factory_unchanged(user, expected):
    assert can_set_sheet_factory(user) is expected


def test_combined_team_is_pc_same_but_button_axis_string_differs(monkeypatch):
    """겸직 팀(도면 능력을 가진 다른 팀 코드): 술어는 참이지만 작업실 라우트의 글자 비교 ``== 'DRAWING'`` 은 거짓 — 차이는 알고 둔다."""
    monkeypatch.setitem(order_mutation_policy._TEAM_CAPABILITY_ALIASES, "COMBO", ("DRAWING",))
    user = _u(team="COMBO")
    assert is_drawing_team_member(user) is True
    assert (user.team or "").strip() != "DRAWING"


def test_applies_needs_switch_and_audience(monkeypatch):
    monkeypatch.delenv(tablet_pc_same.SWITCH_ENV, raising=False)
    assert tablet_pc_same.applies(_u()) is False  # 기본 꺼짐
    monkeypatch.setenv(tablet_pc_same.SWITCH_ENV, "true")
    assert tablet_pc_same.applies(_u()) is True
    assert tablet_pc_same.applies(_u(role="ADMIN", team="CS")) is True
    assert tablet_pc_same.applies(_u(team="SALES")) is False
    assert tablet_pc_same.applies(_u(role="ADMIN", partner_org_id=1)) is False
    assert tablet_pc_same.applies(_u(role="ADMIN", is_active=False)) is False
    assert tablet_pc_same.applies(None) is False


# --- 2. 라우트 ---------------------------------------------------------------


def _seed() -> int:
    n = next(_seq)
    order = Order(
        received_date="2026-12-01", customer_name=f"같은화면{n}", phone=f"010-7100-{n:04d}", address="서울",
        product="붙박이장", status="DRAWING", manager_name="강민경", is_erp_order=True, erp_stage_code="DRAWING",
        erp_construction_date="2026-12-28",
        structured_data={
            "workflow": {"stage": "DRAWING"},
            "parties": {"customer": {"name": f"같은화면{n}"}, "manager": {"name": "강민경"}},
            "schedule": {"construction": {"date": "2026-12-28"}},
            "drawing_status": "PENDING", "drawing_current_files": [], "drawing_transfer_history": [],
            "assignments": {"drawing_assignee_user_ids": []}, "drawing_assignees": [],
        },
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _login(client, monkeypatch, *, role, team, switch):
    n = next(_seq)
    user = User(username=f"pcsame_{n}", password=generate_password_hash("x"), role=role, team=team,
                name=f"가짜{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    if switch:
        monkeypatch.setenv(tablet_pc_same.SWITCH_ENV, "true")
    else:
        monkeypatch.delenv(tablet_pc_same.SWITCH_ENV, raising=False)
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _page(client, path):
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    client.set_cookie("foms_vw", "wide", domain="localhost")
    resp = client.get(path, headers=SHELL)
    assert resp.status_code == 200, (path, resp.status_code)
    return resp.get_data(as_text=True)


GALLERY = 'class="foms-drawing-workshop"'
PC_CARD = "erp-drawing-dashboard-desktop-card"
MARK = re.compile(r'class="[^"]*\bdw-pc-same\b')


@pytest.mark.parametrize("role, team", [("STAFF", "DRAWING"), ("MANAGER", "DRAWING"), ("ADMIN", "CS")])
def test_list_and_detail_get_marker_and_no_gallery(client, monkeypatch, role, team):
    _login(client, monkeypatch, role=role, team=team, switch=True)
    oid = _seed()
    lst = _page(client, "/erp/drawing-workbench")
    assert MARK.search(lst) and GALLERY not in lst and PC_CARD in lst
    detail = _page(client, f"/erp/drawing-workbench/{oid}")
    assert MARK.search(detail)


@pytest.mark.parametrize("role, team, switch", [("STAFF", "SALES", True), ("STAFF", "DRAWING", False), ("ADMIN", "CS", False)])
def test_negative_control_sales_or_switch_off_keeps_gallery(client, monkeypatch, role, team, switch):
    _login(client, monkeypatch, role=role, team=team, switch=switch)
    oid = _seed()
    lst = _page(client, "/erp/drawing-workbench")
    assert not MARK.search(lst) and GALLERY in lst
    assert not MARK.search(_page(client, f"/erp/drawing-workbench/{oid}"))


# --- 3. CSS 글자 확인 ---------------------------------------------------------


def _rules(text: str):
    """주석을 뺀 CSS 에서 (앞머리, 안쪽) 규칙 쌍을 센다(``{`` 가 있는 줄 기준의 거친 쪼개기)."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.findall(r"([^{}@;]+)\{([^{}]*)\}", text)


def _selectors(css: str):
    return [s.strip() for head, _ in _rules(css) for s in head.split(",") if s.strip()]


def test_gallery_css_hide_and_show_rules_step_back():
    css = (CSS / "foms-tablet-drawing-gallery.css").read_text(encoding="utf-8")
    for needle in (".foms-drawing-legacy-table", ".dw-process-map", ".erp-drawing-dashboard-desktop-card",
                   "body.erp-mobile-v2-layout .foms-drawing-gallery"):
        hits = [s for s in _selectors(css) if s.endswith(needle) and "erp-mobile-v2-layout" in s]
        assert hits, needle
        assert all(GUARD in s for s in hits), (needle, hits)


def test_detail_css_every_rule_steps_back():
    css = (CSS / "foms-tablet-drawing-detail.css").read_text(encoding="utf-8")
    sels = [s for s in _selectors(css) if "erp-mobile-v2-layout" in s]
    assert len(sels) == 5 and all(GUARD in s for s in sels), sels


def test_rail_stays_for_marker_like_other_tabs():
    """12-21 사장님 "다른 탭과 마찬가지로 PC bar는 빼" — 도면 작업실도 레일을 쓰고 본문을 72px 밀어 둔다."""
    css = (CSS / "foms-tablet-rail.css").read_text(encoding="utf-8")
    assert "html:has(.dw-pc-same) .foms-tablet-rail" not in css
    pushes = [s for s in _selectors(css) if "#main-content" in s or ".layout-flash" in s]
    assert pushes and not any(GUARD in s for s in pushes), pushes


def test_landscape_css_only_button_and_nav_height_step_back():
    css = (CSS / "foms-tablet-landscape.css").read_text(encoding="utf-8")
    sels = _selectors(css)
    for tail in ("body.erp-mobile-v2-layout .erp-pro-btn", "body.erp-mobile-v2-layout .erp-pro-nav-item",
                 "body.erp-mobile-v2-layout .erp-pro-btn--icon"):
        hits = [s for s in sels if s.endswith(tail)]
        assert hits and all(GUARD in s for s in hits), (tail, hits)


def test_shell_bridge_hides_pc_header_and_nav_for_marker_too():
    """도면 작업실(표식 있음)도 태블릿 가로에서 PC 머리 줄 · 위 메뉴 · 탭 줄을 숨긴다(12-21)."""
    css = (CSS / "erp-pro" / "13-foms-shell-bridge.css").read_text(encoding="utf-8")
    hides = [s for s in _selectors(css) if "body:has(.foms-tablet-rail)" in s]
    for tail in (".layout-header", ".layout-global-nav", ".erp-pro-nav"):
        assert any(s.endswith(tail) for s in hides), tail
    assert not any(GUARD in s for s in hides), hides


def test_guard_is_zero_specificity_wrapper():
    """:where 로 감싸 표식 없는 화면의 겹침 순서(특이도)가 지금과 같다."""
    for rel in ("foms-tablet-drawing-gallery.css", "foms-tablet-drawing-detail.css", "foms-tablet-landscape.css"):
        css = (CSS / rel).read_text(encoding="utf-8")
        assert ":where(" + GUARD + ")" in css, rel


def test_font_scale_handle_touch_size_steps_back():
    """머리 줄 [글자 - 100% +] 44px 보정(foms-ui-zoom.css)도 표식 앞에서 물러난다 — 그래야 [← ERP] 단추도 PC 높이다."""
    css = (ROOT / "static" / "css" / "components" / "foms-ui-zoom.css").read_text(encoding="utf-8")
    block = css[css.index("@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {\n  /* 도면 작업실"):]
    sels = [s for s in _selectors(block) if ".foms-fs" in s]
    assert len(sels) == 5 and all(GUARD in s for s in sels), sels
    # 그림 보기 화살표는 도면 작업실과 무관해서 그대로 둔다.
    assert "#global-image-viewer .global-viewer-nav" in block
