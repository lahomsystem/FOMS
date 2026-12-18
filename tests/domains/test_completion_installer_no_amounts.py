"""완료 탭 — 시공 기사에게는 금액을 내려보내지 않는다(2026-12-16).

태블릿 가로 코호트에서 시공팀도 금액 보드(출고가 · 예약금 · 잔금 · 미수 합계)를 받던 길을 서버에서 막는다. CSS 로 숨기는 게 아니라
보드 자체를 안 그리고, 정산 시트 · CSV 에도 금액이 없다. 대신 기사님 사진 화면(.foms-completion-photo-review)이 그대로 남는다.
2026-12-18 부터는 CS 태블릿도 금액 보드 없이 PC 세 칸 화면을 본다(CSV 금액 열은 그대로).
"""

from __future__ import annotations

from functools import partial
from types import SimpleNamespace

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.web.cs.completion_dashboard import _completion_amounts_visible
from models import Order
from tests.support.session_login import login_new_user

_make_user = partial(login_new_user, role="STAFF", name_suffix="", returns="user")
GRID_TAG = 'class="foms-completion-grid"'


def _enable_v2(client, monkeypatch, user_id: int) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user_id))
    client.set_cookie("foms_ptr", "coarse", domain="localhost")


def _done_order(manager_name: str) -> Order:
    today = get_today_kst().isoformat()
    sd = {
        "workflow": {"stage": "COMPLETED"},
        "parties": {"customer": {"name": "금액시험", "phone": "010-0000-0000"}},
        "schedule": {"construction": {"date": today}},
        "items": [{"product_name": "거실장", "name": "거실장", "quantity": 1, "price": 1234567}],
    }
    order = Order(
        received_date=today, customer_name="금액시험", phone="010-0000-0000", address="서울 어딘가 1", product="거실장",
        manager_name=manager_name, status="COMPLETED", is_erp_order=True, structured_data=sd,
        erp_stage_code="COMPLETED", erp_construction_date=today,
    )
    db_session.add(order)
    db_session.commit()
    return order


def test_amount_predicate_blocks_installer_only() -> None:
    def user(team: str, role: str = "STAFF") -> SimpleNamespace:
        return SimpleNamespace(team=team, role=role, partner_org_id=None, id=1, username="u", name="u")

    assert _completion_amounts_visible(user("CONSTRUCTION")) is False
    assert _completion_amounts_visible(user("PRODUCTION")) is False
    assert _completion_amounts_visible(user("CS")) is True
    assert _completion_amounts_visible(user("CONSTRUCTION", role="ADMIN")) is True   # 관리자는 팀과 상관없이 본다


def test_installer_tablet_landscape_gets_photo_screen_without_amounts(client, monkeypatch) -> None:
    installer = _make_user(client, "cmp_field_amt", team="CONSTRUCTION")
    order_id = _done_order(installer.name).id
    _enable_v2(client, monkeypatch, installer.id)
    html = client.get("/erp/completion").get_data(as_text=True)
    assert GRID_TAG not in html and "미수 합계" not in html and "1,234,567" not in html
    assert "foms-completion-photo-review" in html and 'data-completion-view="field"' in html

    sheet = client.get(f"/erp/completion/tablet-sheet/{order_id}")
    assert sheet.status_code == 200
    sheet_html = sheet.get_data(as_text=True)
    assert "foms-completion-sheet__amounts" not in sheet_html and "1,234,567" not in sheet_html

    csv_text = client.get("/erp/completion/export.csv").get_data(as_text=True)
    assert "출고가" not in csv_text and "완료일,고객,제품,현금영수증,정산상태" in csv_text


def test_cs_tablet_landscape_gets_pc_screen_not_amount_board(client, monkeypatch) -> None:
    """태블릿도 PC 세 칸 화면 — 옛 금액 보드는 누구에게도 안 그린다(2026-12-18 사장님 지시). CSV 금액 열은 그대로."""
    _done_order("관리")
    cs = _make_user(client, "cmp_cs_amt", team="CS")
    _enable_v2(client, monkeypatch, cs.id)
    html = client.get("/erp/completion").get_data(as_text=True)
    assert GRID_TAG not in html and "미수 합계" not in html
    assert "foms-cmp-desk" in html and 'data-completion-view="boss"' in html
    assert "출고가,예약금,잔금" in client.get("/erp/completion/export.csv").get_data(as_text=True)
