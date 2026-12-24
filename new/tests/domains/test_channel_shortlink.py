"""옛 채널톡 주문 화면(WAM)에서 남은 주소 — 짧은 링크 ``/w/<토큰>`` 과 ``/channel/wam/`` 안내."""

from db import db_session
from models import Order
from tests.support.wam_tokens import make_short_link_token


def _create_order():
    order = Order(
        received_date="2026-03-27",
        customer_name="ERP Order",
        phone="000-0000-0000",
        address="-",
        product="ERP Order",
        status="RECEIVED",
        is_erp_order=True,
        structured_data={"workflow": {"stage": "DRAWING"}},
    )
    db_session.add(order)
    db_session.commit()
    return order


def _assert_redirects_to_mobile_detail(client, app, **token_options):
    with app.app_context():
        order_id = _create_order().id
        token = make_short_link_token(order_id, **token_options)

    response = client.get(f"/w/{token}", follow_redirects=False)

    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/erp/orders/{order_id}/mobile")


def _assert_error_page(response, status_code, message):
    body = response.get_data(as_text=True)
    assert response.status_code == status_code
    assert "wam-error-state" in body
    assert "접근할 수 없습니다" in body
    assert message in body
    assert "<script" not in body


def test_short_link_redirects_to_mobile_order_detail(client, app):
    _assert_redirects_to_mobile_detail(client, app)


def test_short_link_works_with_wam_feature_flag_off(client, app, monkeypatch):
    monkeypatch.setenv("CHANNEL_WAM_ENABLED", "false")
    _assert_redirects_to_mobile_detail(client, app)


def test_short_link_needs_no_manager_binding(client, app):
    _assert_redirects_to_mobile_detail(client, app, manager_id="unknown-manager")


def test_short_link_rejects_invalid_token(client):
    response = client.get("/w/not-a-token", follow_redirects=False)

    _assert_error_page(response, 401, "Invalid or expired link")


def test_retired_wam_page_answers_410(client):
    response = client.get("/channel/wam/")

    _assert_error_page(response, 410, "Channel WAM page has been retired. Use the mobile ERP order detail.")
