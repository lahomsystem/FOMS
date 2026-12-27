"""태블릿 옆 메뉴 · 목록 카드 · 주소 약속: 옛 코드와 새 코드가 같은 답을 내는가."""
from __future__ import annotations

from itertools import product
from typing import Any

import pytest
from flask import request

import foms.services.common.erp_navigation_contract as old_nav
import foms.services.foms_split_view as old
import foms.services.gnav_contract as old_gnav
from foms.areas.frame import gnav, nav_rules, split_view
from foms.core.access import ROLES, TEAMS
from models import User

PATHS = ["", "/", "/erp/dashboard", "/erp/dashboard/", "/erp/measurement/42", "/erp/ashley", "/erp/as",
         "/erp/history", "/erp/history/", "/erp/production", "/erp/production/home", "/erp/production/sheet/3",
         "/erp/productionx", "/wdcalculator", "/wdcalculator/x", "/wdcalculatorx", "/erp/settlement",
         "/erp/partner-statements/2", "/erp/construction/dashboard", "/erp/construction", "/erp/completion",
         "/erp/shipment", "/erp/drawing-workbench/7", "/my/commission", "/edit/1", None]
ACTIVE = ["dashboard", "calculator", "production", "drawing_workbench", "history", "my_commission", "", "없음"]


def _users() -> list[Any]:
    users: list[Any] = [None]
    for n, (role, team, partner) in enumerate(product([*ROLES, None], [*TEAMS, None, " CONSTRUCTION "], [None, 3])):
        users.append(User(id=n + 1, username=f"s{n}", role=role, team=team, is_active=True, partner_org_id=partner))
    return users


def test_constants_are_the_same() -> None:
    names = [name for name in dir(old_nav) if name.isupper()]
    for name in names:
        assert getattr(nav_rules, name) == getattr(old_nav, name), name
    assert len(names) == len([name for name in dir(nav_rules) if name.isupper()])
    assert frozenset(nav_rules.ERP_FRAGMENT_READY_PATHS) <= frozenset(nav_rules.ERP_PRIMARY_NAV_PATHS)
    assert len(nav_rules.ERP_PRIMARY_NAV_PATHS) == len(frozenset(nav_rules.ERP_PRIMARY_NAV_PATHS))


@pytest.mark.parametrize("path", PATHS)
def test_lit_line_for_a_path(path: str) -> None:
    assert split_view.resolve_tablet_rail_active_id(path) == old.resolve_tablet_rail_active_id(path)


def test_side_menu_for_every_user(app: Any) -> None:
    for user, active in product(_users(), ACTIVE):
        who = (getattr(user, "role", None), getattr(user, "team", None), active)
        with app.test_request_context("/erp/dashboard"):
            assert split_view.build_split_side_items(user, active_id=active, here="/erp/dashboard") == \
                old.build_split_side_items(user, active_id=active), who
    with app.app_context():
        for user, path in product(_users(), ("/erp/production/sheet/1", "/wdcalculator", "/edit/1")):
            assert split_view.build_tablet_rail_items(user, path) == old.build_tablet_rail_items(user, path)


@pytest.mark.parametrize("path", ["/my/commission", "/my/commission/", "/erp/dashboard", "/wdcalculator"])
def test_side_menu_for_a_freelancer(app: Any, monkeypatch: pytest.MonkeyPatch, path: str) -> None:
    lines = [{"id": key, "label": key, "icon": "i", "href": href} for key, href in (
        ("drawing", "/erp/drawing-workbench"), ("wdcalculator", "/wdcalculator"), ("my_commission", "/my/commission"))]
    for code in (old, split_view):
        monkeypatch.setattr(code, "could_be_freelancer", lambda user: True)
        monkeypatch.setattr(code, "is_freelancer_user", lambda user: True)
        monkeypatch.setattr(code, "freelancer_menu_items", lambda: lines)
    user = User(id=1, username="f", role="STAFF", team="SALES", is_active=True)
    for active in ACTIVE:
        with app.test_request_context(path):
            assert split_view.build_split_side_items(user, active_id=active, here=path) == \
                old.build_split_side_items(user, active_id=active)
            assert len(split_view.build_split_side_items(user, active_id=active, here=path)) == 3
    with app.test_request_context(path):
        assert split_view.build_tablet_rail_items(user, path, here=path) == old.build_tablet_rail_items(user, path)
        with monkeypatch.context() as staff:
            staff.setattr(split_view, "could_be_freelancer", lambda user: False)
            assert len(split_view.build_split_side_items(user, here=path)) > 3
    # 요청 밖에서는 프리랜서 설정을 읽지 않고 직원 메뉴를 만든다.
    with app.app_context():
        assert split_view.build_split_side_items(user) == old.build_split_side_items(user)


def test_list_cards() -> None:
    rows: list[dict[str, Any]] = [
        {},
        {"id": 0, "customer_name": "홍길동"},
        {"id": "7", "customer_name": "김철수", "stage": "실측", "stage_code": "MEASURE", "measurement_date": "2030-01-02",
         "phone": "010-0000-1234", "address": "가상 주소", "manager_name": "이영희", "product_subtitle": "붙박이장"},
        {"id": 8, "stage_badge_label": "시공 중", "stage": "시공", "construction_date": "2030-02-03"},
        # 숫자가 섞여 와도 글로 바꿔 보이고, 두 날짜가 다 있으면 단계가 고른다.
        {"id": 5, "customer_name": 1, "product_subtitle": 2, "phone": 3, "address": 4, "manager_name": 5, "stage": 6},
        {"id": 6, "stage": "시공", "measurement_date": "2030-01-02", "construction_date": "2030-02-03"},
        {"id": 4, "stage_code": "CONSTRUCTION", "measurement_date": "2030-01-02", "construction_date": "2030-02-03"},
        *({"id": n} for n in range(9, 50)),
    ]
    assert split_view.build_split_master_cards(rows) == old.build_split_master_cards(rows)
    for active, can_open in product([None, 7, 8], [True, False]):
        assert split_view.build_split_master_cards(rows, active_order_id=active, can_open=can_open) == \
            old.build_split_master_cards(rows, active_order_id=active, can_open=can_open)


@pytest.mark.parametrize("url,headers", [
    ("/", {}), ("/?view=nav-fragment", {}), ("/?view= nav-fragment ", {}), ("/?view=list", {}),
    ("/", {"X-FOMS-GNAV": "1"}), ("/", {"X-FOMS-GNAV": " 1 "}), ("/", {"X-FOMS-GNAV": "0"}),
])
def test_which_frame_the_order_list_takes(app: Any, url: str, headers: dict[str, str]) -> None:
    with app.test_request_context(url, headers=headers):
        wants = gnav.wants_gnav_fragment(request.headers.get("X-FOMS-GNAV"), request.args.get("view"))
        assert wants == old_gnav.wants_gnav_fragment()
        assert gnav.gnav_orders_layout_parent(wants) == old_gnav.gnav_orders_layout_parent()
