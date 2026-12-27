"""대시보드 나눠 보기(폭 992~1365 의 PC 창)의 옆 칸에 여는 주문 화면.

예전에는 화면 조각을 대시보드에 끼워 넣어, 주문 화면 스크립트가 준비를 못 해 [저장]과 [AS 접수]가 눌리지 않았다
(2026-12-25). 이제 옆 칸은 iframe 이고 주문 화면을 ``?pane=1`` 로 연다.
"""

from __future__ import annotations

import pytest

from db import db_session
from models import Order
from tests.contracts.wdcalculator._node_runner import run_wdcalculator_node_check
from tests.domains.test_erp_add_order_autosave import _login
from tests.support import alerts_paths
from tests.support import order_edit_paths as edit_paths
from tests.support.frame_paths import with_old_tags

#: 바깥 화면이 이미 맡아서, 옆 칸에 또 있으면 두 번 울리거나 두 번 뜨는 것.
OUTER_ONLY = (alerts_paths.urgent_script, alerts_paths.sync_script, "foms-drawing-alert.js", alerts_paths.panel_script, "overlay-fab")


@pytest.fixture()
def order_id(app) -> int:
    with app.app_context():
        order = Order(received_date="2026-12-01", customer_name="시험손님", phone="010-0000-0000", address="서울 어딘가 1",
                      product="시험장", is_erp_order=True, structured_data={"items": [{"product_name": "시험장"}]})
        db_session.add(order)
        db_session.commit()
        return order.id


def test_pane_leaves_menus_and_alerts_to_the_outer_page(client, app, order_id) -> None:
    _login(client, app, "pane_user")
    whole = with_old_tags(client.get(f"/edit/{order_id}?open=erp-order").get_data(as_text=True))
    pane = with_old_tags(client.get(f"/edit/{order_id}?open=erp-order&pane=1").get_data(as_text=True))
    assert [name for name in OUTER_ONLY if name not in whole] == []
    assert [name for name in OUTER_ONLY if name in pane] == []
    assert ("foms-edit-pane" in whole.split("<body", 1)[1].split(">", 1)[0], "foms-edit-pane" in pane.split("<body", 1)[1].split(">", 1)[0]) == (False, True)
    assert edit_paths.SHARED_JS in pane and edit_paths.AUTOSAVE_JS in pane


def test_pane_opens_leaves_and_saves() -> None:
    """옆 칸 열기 · 다른 화면으로 나가기(split-shell.js)와 저장 뒤 이동(erp-order-shared.js)을 node 로 돌려 본다."""
    run_wdcalculator_node_check("tests/support/dashboard_order_pane_node_checks.js")


@pytest.mark.parametrize(("role", "team", "opens"), [("STAFF", "CS", True), ("STAFF", "SHIPMENT", True), ("STAFF", "DRAWING", False), ("VIEWER", "CS", False)])
def test_card_opens_the_pane_only_for_people_who_can_open_the_order(client, app, order_id, monkeypatch, role, team, opens) -> None:
    """주문 화면을 못 여는 사람의 카드에는 옆 칸 주소가 없다 — 있으면 되돌림이 대시보드를 밀어낸다. 주문 화면의 판정과 같아야 한다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    _login(client, app, f"pane_{role}_{team}".lower(), role=role, team=team)
    board = client.get("/erp/dashboard").get_data(as_text=True)
    assert f'data-order-id="{order_id}"' in board
    assert (f'data-detail-href="/edit/{order_id}?' in board) is opens
    assert (client.get(f"/edit/{order_id}?open=erp-order&pane=1").status_code == 200) is opens
