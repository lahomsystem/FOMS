"""견적 저장 · 찾기 · 지우기와 주문 잇기의 답 모양."""


from db import db_session
from models import Order
from wdcalculator_db import wd_calculator_session
from wdcalculator_models import (
    EstimateOrderMatch,
)


def _create_order(**overrides) -> Order:
    """Create a minimal FOMS order row for WDCalculator search/match contracts."""
    payload = {
        "received_date": "2026-04-12",
        "customer_name": "WD Order Contract",
        "phone": "010-2222-3333",
        "address": "Seoul",
        "product": "Wardrobe",
        "status": "RECEIVED",
        "structured_data": {},
    }
    payload.update(overrides)
    order = Order(**payload)
    db_session.add(order)
    db_session.commit()
    return order


def test_wdcalculator_save_and_load_estimate_smoke(wdcalculator_settings_env, login):
    """Core WDCalculator API flow must keep save -> load roundtrip working."""
    client = login

    estimate_data = {
        "items": [{"product_id": 1, "width_mm": 300}],
        "totals": {
            "base_price": 1000,
            "final_price": 1000,
        },
    }
    save_response = client.post(
        "/api/wdcalculator/save-estimate",
        json={"customer_name": "WD Smoke", "estimate_data": estimate_data},
    )

    assert save_response.status_code == 200
    save_payload = save_response.get_json()
    assert save_payload["success"] is True
    assert isinstance(save_payload["estimate_id"], int)

    load_response = client.get(f"/api/wdcalculator/estimate/{save_payload['estimate_id']}")

    assert load_response.status_code == 200
    load_payload = load_response.get_json()
    assert load_payload["success"] is True
    assert load_payload["estimate"]["customer_name"] == "WD Smoke"
    assert load_payload["estimate"]["estimate_data"] == estimate_data


def test_wdcalculator_search_and_delete_estimate_smoke(wdcalculator_settings_env, login):
    """Sidebar estimate APIs must preserve search -> delete behavior."""
    client = login
    estimate_data = {
        "items": [{"product_id": 1, "width_mm": 300}],
        "basePrice": 1000,
        "additionalPrice": 500,
        "totalPrice": 1500,
    }

    save_response = client.post(
        "/api/wdcalculator/save-estimate",
        json={"customer_name": "WD Sidebar", "estimate_data": estimate_data},
    )

    assert save_response.status_code == 200
    saved_id = save_response.get_json()["estimate_id"]

    search_response = client.get("/api/wdcalculator/search-estimates?customer_name=Sidebar")

    assert search_response.status_code == 200
    search_payload = search_response.get_json()
    assert search_payload["success"] is True
    matched_estimate = next(
        estimate for estimate in search_payload["estimates"] if estimate["id"] == saved_id
    )
    assert matched_estimate["customer_name"] == "WD Sidebar"
    assert matched_estimate["estimate_data"] == estimate_data
    assert matched_estimate["created_at"]

    delete_response = client.delete(f"/api/wdcalculator/estimate/{saved_id}")

    assert delete_response.status_code == 200
    delete_payload = delete_response.get_json()
    assert delete_payload["success"] is True

    post_delete_search = client.get("/api/wdcalculator/search-estimates?customer_name=Sidebar")
    post_delete_payload = post_delete_search.get_json()
    assert post_delete_payload["success"] is True
    assert all(estimate["id"] != saved_id for estimate in post_delete_payload["estimates"])


def test_wdcalculator_search_estimates_multi_field_filter(wdcalculator_settings_env, login):
    """Sidebar search must match amount (comma/digits), product name, and estimate id."""
    client = login
    # 운영 저장 shape 정합: top-level totalPrice + estimates[] (finalPrice 미저장)
    estimate_data = {
        "estimates": [
            {
                "displayName": "슬라이딩장",
                "productName": "슬라이딩장",
                "widthMm": 2400,
                "totalPrice": 1417280,
            }
        ],
        "totalBasePrice": 1417280,
        "totalAdditionalPrice": 0,
        "totalPrice": 1417280,
        "coupon_discount": 0,
        "shipping_cost": 0,
        "shipping_included": True,
        "notes": [],
    }

    save_response = client.post(
        "/api/wdcalculator/save-estimate",
        json={"customer_name": "금액검색고객", "estimate_data": estimate_data},
    )
    assert save_response.status_code == 200
    saved_id = save_response.get_json()["estimate_id"]

    def _assert_hit(query: str, *, param: str = "customer_name") -> None:
        response = client.get(f"/api/wdcalculator/search-estimates?{param}={query}")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["success"] is True
        assert any(estimate["id"] == saved_id for estimate in payload["estimates"]), (
            f"{param}={query}"
        )

    _assert_hit("금액검색")
    _assert_hit("1,417,280")
    _assert_hit("1417280")
    _assert_hit("1417")  # 4자리+ 부분일치
    _assert_hit("슬라이딩")
    _assert_hit(str(saved_id))
    _assert_hit("금액검색", param="q")  # alias

    empty = client.get("/api/wdcalculator/search-estimates")
    empty_payload = empty.get_json()
    assert empty_payload["success"] is True
    assert any(estimate["id"] == saved_id for estimate in empty_payload["estimates"])

    miss = client.get("/api/wdcalculator/search-estimates?customer_name=존재하지않는견적XYZ")
    miss_payload = miss.get_json()
    assert miss_payload["success"] is True
    assert all(estimate["id"] != saved_id for estimate in miss_payload["estimates"])


def test_wdcalculator_search_orders_api_keeps_legacy_success_shape(
    wdcalculator_settings_env, login
):
    """Order-match search must keep the legacy `{success, orders, count}` payload surface."""
    client = login
    order = _create_order(
        customer_name="WD Match Customer",
        phone="010-9876-5432",
        address="Busan",
        product="Kitchen",
        status="DRAWING",
    )

    response = client.get("/api/wdcalculator/search-orders?customer_name=Match Customer")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["count"] == 1
    assert isinstance(payload["orders"], list)
    order_payload = payload["orders"][0]
    assert order_payload["id"] == order.id
    assert order_payload["customer_name"] == "WD Match Customer"
    assert order_payload["phone"] == "010-9876-5432"
    assert order_payload["address"] == "Busan"
    assert order_payload["product"] == "Kitchen"
    assert order_payload["status"] == "DRAWING"
    assert order_payload["received_date"] == "2026-04-12"


def test_wdcalculator_search_orders_matches_erp_order_structured_customer(
    wdcalculator_settings_env, login
):
    """ERP Order matching must search/display structured customer fields, not only flat legacy columns."""
    client = login
    order = _create_order(
        customer_name="ERP Order",
        phone="000-0000-0000",
        address="-",
        product="ERP Order",
        status="DRAWING",
        is_erp_order=True,
        structured_data={
            "workflow": {"stage": "DRAWING"},
            "parties": {
                "customer": {
                    "name": "ERP 매칭 고객",
                    "phone": "010-3333-4444",
                }
            },
            "site": {
                "address_full": "서울 강남구 ERP로 10",
                "address_main": "서울 강남구 ERP로 10",
            },
            "items": [{"product_name": "ERP 붙박이장"}],
        },
    )
    order_id = order.id

    response = client.get(
        "/api/wdcalculator/search-orders?customer_name="
        "%EC%9E%90%EB%8F%99%EB%A7%A4%EC%B9%AD"
    )
    assert response.status_code == 200
    assert response.get_json()["count"] == 0

    response = client.get(
        "/api/wdcalculator/search-orders?customer_name="
        "%EB%A7%A4%EC%B9%AD%20%EA%B3%A0%EA%B0%9D"
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["count"] == 1
    order_payload = payload["orders"][0]
    assert order_payload["id"] == order_id
    assert order_payload["customer_name"] == "ERP 매칭 고객"
    assert order_payload["phone"] == "010-3333-4444"
    assert order_payload["address"] == "서울 강남구 ERP로 10"
    assert order_payload["product"] == "ERP 붙박이장"

    save_response = client.post(
        "/api/wdcalculator/save-estimate",
        json={
            "customer_name": "ERP 매칭 고객",
            "estimate_data": {"items": [{"product_id": 1, "width_mm": 300}]},
        },
    )
    estimate_id = save_response.get_json()["estimate_id"]
    match_response = client.post(
        "/api/wdcalculator/match-order",
        json={"estimate_id": estimate_id, "order_id": order_id},
    )

    assert match_response.status_code == 200
    match_payload = match_response.get_json()
    assert match_payload["success"] is True
    match_row = wd_calculator_session.query(EstimateOrderMatch).filter(
        EstimateOrderMatch.id == match_payload["match_id"]
    ).first()
    assert match_row is not None
    assert match_row.estimate_id == estimate_id
    assert match_row.order_id == order_id


def test_wdcalculator_match_order_api_keeps_legacy_success_shape(
    wdcalculator_settings_env, login
):
    """Order-match save path must keep the legacy success/message/match_id payload."""
    client = login
    order = _create_order(customer_name="WD Match Save")
    order_id = order.id
    save_response = client.post(
        "/api/wdcalculator/save-estimate",
        json={
            "customer_name": "WD Match Save",
            "estimate_data": {"items": [{"product_id": 1, "width_mm": 300}]},
        },
    )
    estimate_id = save_response.get_json()["estimate_id"]

    response = client.post(
        "/api/wdcalculator/match-order",
        json={"estimate_id": estimate_id, "order_id": order_id},
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["message"] == "견적과 주문이 매칭되었습니다."
    assert isinstance(payload["match_id"], int)
    match_row = wd_calculator_session.query(EstimateOrderMatch).filter(
        EstimateOrderMatch.id == payload["match_id"]
    ).first()
    assert match_row is not None
    assert match_row.estimate_id == estimate_id
    assert match_row.order_id == order_id


def test_wdcalculator_order_estimates_returns_erp_deposit_for_matched_card(
    wdcalculator_settings_env, login
):
    """Matched estimate cards must receive ERP Order deposits, not only legacy payment_amount."""
    client = login
    order = _create_order(
        customer_name="ERP Order",
        payment_amount=0,
        is_erp_order=True,
        structured_data={
            "payment": {"deposit": {"amount": 100000}},
            "payments": {"deposit": {"amount": 50000}},
        },
    )
    order_id = order.id
    save_response = client.post(
        "/api/wdcalculator/save-estimate",
        json={
            "customer_name": "ERP Deposit Card",
            "estimate_data": {"items": [{"product_id": 1, "width_mm": 300}]},
        },
    )
    estimate_id = save_response.get_json()["estimate_id"]
    match_response = client.post(
        "/api/wdcalculator/match-order",
        json={"estimate_id": estimate_id, "order_id": order_id},
    )
    assert match_response.status_code == 200
    assert match_response.get_json()["success"] is True

    response = client.get(f"/api/wdcalculator/order-estimates/{order_id}")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["count"] == 1
    assert payload["estimates"][0]["id"] == estimate_id
    assert payload["order_payment_amount"] == 100000
    assert payload["order_payment_label"] == "예약금(선금)"
    assert payload["order_payment"]["amount"] == 100000
    assert payload["order_payment"]["payment_amount"] == 100000
    assert payload["order_payment"]["deposit_amount"] == 100000
