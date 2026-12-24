"""ERP 주문과 WDCalculator 견적 사이 회귀 테스트 — 저장은 자동으로 잇지 않고, 이은 것은 풀 수 있다."""
from db import db_session
from models import Order
from wdcalculator_db import wd_calculator_session
from wdcalculator_models import Estimate, EstimateOrderMatch


def _create_order(**overrides) -> Order:
    payload = {
        "received_date": "2026-06-23",
        "customer_name": "현장 고객",
        "phone": "010-1111-2222",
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


def _estimate_data():
    return {
        "estimates": [
            {
                "id": None,
                "productId": 1,
                "productName": "Seed Product",
                "widthMm": 300,
                "basePrice": 1000,
                "options": [],
                "additionalPrice": 0,
                "totalPrice": 1000,
            }
        ],
        "totalBasePrice": 1000,
        "totalAdditionalPrice": 0,
        "totalPrice": 1000,
        "source": "erp_spec_calc",
    }


def test_full_calculator_save_with_order_id_does_not_auto_match_or_link_meta(wdcalculator_settings_env, login):
    """PC split 저장은 견적만 저장하고 주문 매칭/메타 링크는 만들지 않는다."""
    client = login
    order = _create_order(customer_name="Split 고객", structured_data={"meta": {"custom": "keep"}})
    order_id = order.id

    response = client.post(
        "/api/wdcalculator/save-estimate",
        json={
            "order_id": order_id,
            "customer_name": "Split 고객",
            "estimate_data": _estimate_data(),
        },
    )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["matched"] is False
    assert payload["order_id"] == order_id

    matches = wd_calculator_session.query(EstimateOrderMatch).filter(
        EstimateOrderMatch.order_id == order_id
    ).all()
    assert matches == []

    db_session.expire_all()
    refreshed = db_session.query(Order).filter(Order.id == order_id).first()
    meta = (refreshed.structured_data or {}).get("meta") or {}
    assert "wdc_estimate_id" not in meta
    assert meta.get("custom") == "keep"


def test_full_calculator_save_with_order_id_is_idempotent_on_resave(wdcalculator_settings_env, login):
    """Re-saving the same split estimate updates the estimate without creating matches."""
    client = login
    order = _create_order(customer_name="Split 재저장")
    order_id = order.id

    first = client.post(
        "/api/wdcalculator/save-estimate",
        json={
            "order_id": order_id,
            "customer_name": "Split 재저장",
            "estimate_data": _estimate_data(),
        },
    ).get_json()

    updated = _estimate_data()
    updated["totalPrice"] = 3000
    second = client.post(
        "/api/wdcalculator/save-estimate",
        json={
            "order_id": order_id,
            "estimate_id": first["estimate_id"],
            "customer_name": "Split 재저장",
            "estimate_data": updated,
        },
    ).get_json()

    assert second["success"] is True
    assert second["estimate_id"] == first["estimate_id"]
    matches = wd_calculator_session.query(EstimateOrderMatch).filter(
        EstimateOrderMatch.order_id == order_id
    ).all()
    assert matches == []
    estimate = wd_calculator_session.query(Estimate).filter(
        Estimate.id == first["estimate_id"]
    ).first()
    assert estimate.estimate_data["totalPrice"] == 3000


def test_unmatch_order_removes_match_and_clears_meta(wdcalculator_settings_env, login):
    """POST unmatch-order는 매칭 행을 제거하고 meta.wdc_estimate_id를 지운다(견적은 유지)."""
    client = login
    order = _create_order(
        customer_name="매칭 해제",
        structured_data={"meta": {"custom": "keep"}},
    )
    order_id = order.id

    saved = client.post(
        "/api/wdcalculator/save-estimate",
        json={"customer_name": "매칭 해제", "estimate_data": _estimate_data()},
    ).get_json()
    assert saved["success"] is True
    estimate_id = saved["estimate_id"]
    match = client.post(
        "/api/wdcalculator/match-order",
        json={"estimate_id": estimate_id, "order_id": order_id},
    ).get_json()
    assert match["success"] is True

    response = client.post(
        "/api/wdcalculator/unmatch-order",
        json={"estimate_id": estimate_id, "order_id": order_id},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert payload["removed"] == 1

    matches = wd_calculator_session.query(EstimateOrderMatch).filter(
        EstimateOrderMatch.order_id == order_id
    ).all()
    assert matches == []

    estimate = wd_calculator_session.query(Estimate).filter(Estimate.id == estimate_id).first()
    assert estimate is not None

    db_session.expire_all()
    refreshed = db_session.query(Order).filter(Order.id == order_id).first()
    meta = (refreshed.structured_data or {}).get("meta") or {}
    assert "wdc_estimate_id" not in meta
    assert meta.get("custom") == "keep"
