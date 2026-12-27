"""Shipment dashboard mobile/tablet v2 queue surface."""

from __future__ import annotations

import re
from pathlib import Path


from db import db_session
from foms.services.erp_display import get_today_kst
from models import Order, OrderScheduleDate
from functools import partial
from tests.support.session_login import login_admin_user

ROOT = Path(__file__).resolve().parents[2]


_login_admin = partial(login_admin_user, username="shipment_mobile_admin", name="Shipment Mobile Admin")


def test_shipment_phone_template_contract() -> None:
    main = (ROOT / "templates/shipment/partials/dashboard_main.html").read_text(encoding="utf-8")
    dash = (ROOT / "templates/shipment/dashboard.html").read_text(encoding="utf-8")
    phone = (ROOT / "templates/shipment/partials/shipment_phone.html").read_text(encoding="utf-8")
    edit = (ROOT / "templates/shipment/partials/shipment_mobile_edit_sheet.html").read_text(encoding="utf-8")

    assert "{% include 'shipment/partials/shipment_phone.html' %}" in main
    assert "foms-shipment-mobile.css" in dash
    assert "erp-shipment-mobile-v2" in phone
    assert "shipment/partials/shipment_mobile_edit_sheet.html" in phone
    assert "/api/erp/shipment/update/" in edit
    assert "syncShipmentMobileDetail" in edit
    assert "PEOPLE_FIELDS" in edit
    for field in ("site_extra", "construction_time", "drawing_managers", "construction_workers"):
        assert f'name="{field}"' in edit
    for field in ("site_extra", "construction_time", "drawing_managers", "construction_workers"):
        assert field in main


def test_shipment_mobile_sections_do_not_expand_viewport() -> None:
    css = (ROOT / "static/css/components/foms-shipment-mobile.css").read_text(
        encoding="utf-8"
    )

    assert ".erp-shipment-mobile-v2 > *" in css
    assert "min-width: 0;" in css
    assert "max-width: 100%;" in css


def test_shipment_dashboard_renders_mobile_v2_queue_surface(client, monkeypatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    user = _login_admin(client)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))

    response = client.get("/erp/shipment")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'data-erp-mobile-v2="true"' in body
    assert "foms-mobile-v2-dashboard" in body
    assert 'class="ship-ph-dates"' in body
    assert "이 날은 출고가 없어요" in body


def test_shipment_phone_shows_row_and_sheet(client, monkeypatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    user = _login_admin(client)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))

    today = get_today_kst().strftime("%Y-%m-%d")
    order = Order(
        received_date=today,
        customer_name="출고 모바일 고객",
        phone="010-1000-2000",
        address="서울시 출고구 모바일로 1",
        product="싱크대",
        status="IN_CONSTRUCTION",
        scheduled_date=today,
        manager_name="출고담당",
        is_erp_order=True,
        structured_data={
            "workflow": {"stage": "SHIPMENT"},
            "parties": {
                "customer": {"name": "출고 모바일 고객", "phone": "010-1000-2000"},
                "manager": {"name": "출고담당"},
            },
            "site": {"address_full": "서울시 출고구 모바일로 1"},
            "schedule": {"construction": {"date": today}},
            "items": [{"product_name": "싱크대", "spec_width": "1200"}],
            "shipment": {
                "construction_time": "오전 10:30",
                "drawing_managers": ["도면1"],
                "construction_workers": ["시공1"],
                "site_extra": [{"text": "엘리베이터 사용"}],
            },
        },
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(
        OrderScheduleDate(
            order_id=order.id,
            kind="construction",
            date=today,
            source="shipment_mobile_test",
        )
    )
    db_session.commit()

    response = client.get("/erp/shipment")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    row = body.split(f'data-ship-ph-row="{order.id}"', 1)[1].split("</button>", 1)[0]
    assert "출고 모바일 고객" in row and "오전 10:30" in row and "싱크대" in row
    assert "출고 정보 수정" in body
    sheet = client.get(f"/erp/shipment/tablet-sheet/{order.id}?date={today}&face=phone").get_data(as_text=True)
    for text in ("ship-ph-sheet", "data-shipment-mobile-edit-trigger", "오전 10:30", "도면1", "시공1", "엘리베이터 사용"):
        assert text in sheet, text


def test_shipment_mobile_gate_follows_shell_matrix() -> None:
    """셸 매트릭스 통합(2026-07-12): 출고 모바일 UI 게이트는 폭 단독(max-width:
    1365.98px)이 아니라 폰(<992) + 태블릿 세로(≥992 coarse portrait) 열거식이어야
    한다. 구 단독 폭 arm이 되살아나면 iPad 가로(1180)에서 출고만 폰 UI가 떠
    태블릿 모드(PC 표면+레일)가 깨진다(회귀). 태블릿 가로·992–1365 fine/none 창은
    PC 표면을 유지한다.

    foms-shell.css/foms-split-view.css의 매트릭스 열거와 동일한 tablet-portrait
    조건을 공유한다(shell 파일은 별도 계약 테스트가 잠근다)."""
    css = (ROOT / "static/css/components/foms-shipment-mobile.css").read_text(
        encoding="utf-8"
    )
    norm = re.sub(r"\s+", " ", css)

    # 구 폭 단독 게이트 부재 — 폰·태블릿 전부를 폰 UI로 강제하던 회귀 원인.
    assert "@media (max-width: 1365.98px) {" not in norm
    assert "@media (min-width: 992px) and (max-width: 1365.98px) {" not in norm

    # 신규 모바일 UI 표시 arm = 폰 + 태블릿 세로 열거.
    assert (
        "@media (max-width: 991.98px), "
        "((min-width: 992px) and (pointer: coarse) and (orientation: portrait)) {"
        in norm
    )
    # 신규 밴드 정제 arm(720px 중앙 + 4열 디테일) = 태블릿 세로 전용.
    assert (
        "@media ((min-width: 992px) and (pointer: coarse) and (orientation: portrait)) {"
        in norm
    )


def _partner_ship_order(today: str) -> Order:
    from models import PartnerOrg

    org = PartnerOrg(name="입금 시험 협력사")
    db_session.add(org)
    db_session.flush()
    order = Order(
        received_date=today, customer_name="입금 대기 고객", phone="010-3000-4000", address="서울시 입금로 1",
        product="붙박이장", status="IN_CONSTRUCTION", scheduled_date=today, is_erp_order=True, partner_org_id=org.id,
        structured_data={"workflow": {"stage": "SHIPMENT"}, "parties": {"customer": {"name": "입금 대기 고객"}},
                         "schedule": {"construction": {"date": today}}, "items": [{"product_name": "붙박이장"}]},
    )
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=today, source="shipment_mobile_test"))
    db_session.commit()
    return order


def test_shipment_phone_sheet_shows_partner_unpaid(client, monkeypatch) -> None:
    """협력사 주문 "입금 대기"는 휴대폰 세부 창에도 보인다(PC 표 · 태블릿과 같은 값). 대조군: 다 받은 주문은 없음."""
    import tests.support.ship_board_paths as phone_sheet

    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    user = _login_admin(client)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    today = get_today_kst().strftime("%Y-%m-%d")
    order_id = _partner_ship_order(today).id
    url = f"/erp/shipment/tablet-sheet/{order_id}?date={today}&face=phone"
    seen: list[list[int]] = []

    def unpaid(_db, ids):
        seen.append(list(ids))
        return {order_id}

    monkeypatch.setattr(*phone_sheet.patch_target("unpaid_order_ids"), unpaid)
    body = client.get(url).get_data(as_text=True)
    assert seen and order_id in seen[0]
    assert "data-shipment-partner-unpaid" in body and "입금 대기</p>" in body

    monkeypatch.setattr(*phone_sheet.patch_target("unpaid_order_ids"), lambda _db, _ids: set())
    paid = client.get(url).get_data(as_text=True)
    assert "입금 대기 고객" in paid and "data-shipment-partner-unpaid" not in paid
