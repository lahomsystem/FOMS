"""Regression tests for WDCalculator product settings persistence."""
import json


from wdcalculator_db import wd_calculator_session
from wdcalculator_models import (
    WDCalculatorProductSettings,
)


def _write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_wdcalculator_products_api_keeps_legacy_success_shape(
    wdcalculator_settings_env, login
):
    """Product catalog loader must keep the legacy `{success, products}` payload shape."""
    client = login

    response = client.get("/api/wdcalculator/products")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["success"] is True
    assert isinstance(payload["products"], list)
    first_product = payload["products"][0]
    assert first_product["id"] == 1
    assert first_product["name"] == "Seed Product"
    assert first_product["pricing_type"] == "30cm"
    assert first_product["additional_options"] == []
    assert first_product["coupon_type"] == "percentage"
    assert first_product["coupon_value"] == 0
    assert first_product["price_30cm"] == 1000
    assert first_product["price_1cm"] == 10


def test_wdcalculator_product_settings_page_exposes_category(wdcalculator_settings_env, login):
    """제품 설정 페이지는 제품 카테고리 입력칸과 목록 컬럼을 노출해야 한다."""
    client = login

    response = client.get("/wdcalculator/product-settings")

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'id="productCategory"' in body
    assert 'name="category"' in body
    assert "<th>카테고리</th>" in body


def test_wdcalculator_product_save_persists_category(wdcalculator_settings_env, login):
    """제품 저장 시 category가 그대로 보존·반환되어야 한다(드롭다운 카테고리 그룹핑 근거)."""
    client = login

    save_response = client.post(
        "/api/wdcalculator/products",
        json={
            "name": "몰딩(푸쉬)",
            "category": "몰딩",
            "pricing_type": "1m",
            "additional_options": [],
            "coupon_type": "percentage",
            "coupon_value": 0,
            "price_1m": 50000,
        },
    )

    assert save_response.status_code == 200
    assert save_response.get_json()["success"] is True

    reloaded = client.get("/api/wdcalculator/products").get_json()["products"]
    saved = next(product for product in reloaded if product["name"] == "몰딩(푸쉬)")
    assert saved["category"] == "몰딩"


def test_wdcalculator_product_settings_orders_by_category_then_name(wdcalculator_settings_env, login):
    """제품 목록은 카테고리 → 제품명 순(미분류 맨 뒤)으로 정렬되어야 한다."""
    client = login
    payloads = [
        {"name": "ZZ제품", "category": "몰딩"},
        {"name": "AA제품", "category": "몰딩"},
        {"name": "MM제품", "category": "가구"},
    ]
    for payload in payloads:
        payload.update(
            {
                "pricing_type": "1m",
                "additional_options": [],
                "coupon_type": "percentage",
                "coupon_value": 0,
                "price_1m": 1000,
            }
        )
        assert client.post("/api/wdcalculator/products", json=payload).get_json()["success"] is True

    body = client.get("/wdcalculator/product-settings").get_data(as_text=True)
    # '가구' < '몰딩' < 미분류(Seed Product), 같은 카테고리 내 이름 오름차순(AA < ZZ).
    i_mm = body.index("<strong>MM제품</strong>")
    i_aa = body.index("<strong>AA제품</strong>")
    i_zz = body.index("<strong>ZZ제품</strong>")
    i_seed = body.index("<strong>Seed Product</strong>")
    assert i_mm < i_aa < i_zz < i_seed


def test_wdcalculator_products_persist_in_db_after_seed_file_changes(wdcalculator_settings_env, login):
    """Saved products must come from DB, not revert to file seed."""
    client = login

    initial_response = client.get("/api/wdcalculator/products")
    assert initial_response.status_code == 200
    initial_products = initial_response.get_json()["products"]
    assert initial_products[0]["name"] == "Seed Product"

    save_response = client.post(
        "/api/wdcalculator/products",
        json={
            "id": 1,
            "name": "Updated Product",
            "pricing_type": "30cm",
            "additional_options": [],
            "coupon_type": "percentage",
            "coupon_value": 0,
            "price_30cm": 2222,
            "price_1cm": 22,
        },
    )
    assert save_response.status_code == 200
    assert save_response.get_json()["success"] is True

    _write_json(
        wdcalculator_settings_env["products_path"],
        {
            "products": [
                {
                    "id": 1,
                    "name": "Wrong Seed Value",
                    "pricing_type": "30cm",
                    "additional_options": [],
                    "coupon_type": "percentage",
                    "coupon_value": 0,
                    "price_30cm": 9999,
                    "price_1cm": 99,
                }
            ]
        },
    )

    wd_calculator_session.expire_all()
    reloaded_response = client.get("/api/wdcalculator/products")
    reloaded_products = reloaded_response.get_json()["products"]
    assert reloaded_products[0]["name"] == "Updated Product"
    assert reloaded_products[0]["price_30cm"] == 2222

    wd_calculator_session.expire_all()
    settings = wd_calculator_session.query(WDCalculatorProductSettings).filter(
        WDCalculatorProductSettings.id == 1
    ).first()
    assert settings is not None
    assert settings.products[0]["name"] == "Updated Product"


def test_wdcalculator_additional_options_persist_in_db_after_seed_file_changes(wdcalculator_settings_env, login):
    """Additional options must keep DB state even if seed files change."""
    client = login

    initial_response = client.get("/api/wdcalculator/additional-options/categories")
    assert initial_response.status_code == 200
    initial_categories = initial_response.get_json()["categories"]
    assert initial_categories[0]["name"] == "기본 옵션"

    save_response = client.post(
        "/api/wdcalculator/additional-options/categories/1/options",
        json={"name": "신규 추가옵션", "price": 12345},
    )
    assert save_response.status_code == 200
    assert save_response.get_json()["success"] is True

    _write_json(
        wdcalculator_settings_env["additional_path"],
        {
            "categories": [
                {
                    "id": 1,
                    "name": "파일 기준값",
                    "options": [],
                }
            ]
        },
    )

    wd_calculator_session.expire_all()
    reloaded_response = client.get("/api/wdcalculator/additional-options/categories")
    reloaded_categories = reloaded_response.get_json()["categories"]

    assert reloaded_categories[0]["name"] == "기본 옵션"
    assert any(
        option["name"] == "신규 추가옵션"
        for option in reloaded_categories[0]["options"]
    )


def test_wdcalculator_option_rename_keeps_its_id(wdcalculator_settings_env, login):
    """Renaming an option keeps its id — brain calc refs point at calc:option/<category id>:<option id>."""
    client = login
    url = "/api/wdcalculator/additional-options/categories/1/options"
    assert client.post(url, json={"name": "두 번째 옵션", "price": 7000}).get_json()["success"] is True
    response = client.post(url, json={"id": 1000, "name": "기본 추가 옵션", "price": 5000})
    assert response.get_json()["success"] is True
    options = client.get("/api/wdcalculator/additional-options/categories").get_json()["categories"][0]["options"]
    assert sorted((o["id"], o["name"]) for o in options) == [(1000, "기본 추가 옵션"), (1001, "두 번째 옵션")]


def test_wdcalculator_notes_persist_in_db_after_seed_file_changes(wdcalculator_settings_env, login):
    """Notes categories must keep DB state even if seed files change."""
    client = login

    initial_response = client.get("/api/wdcalculator/notes/categories")
    assert initial_response.status_code == 200
    initial_categories = initial_response.get_json()["categories"]
    assert initial_categories[0]["name"] == "기본 비고"

    save_response = client.post(
        "/api/wdcalculator/notes/categories/1/options",
        json={"name": "신규 비고 문구"},
    )
    assert save_response.status_code == 200
    assert save_response.get_json()["success"] is True

    _write_json(
        wdcalculator_settings_env["notes_path"],
        {
            "categories": [
                {
                    "id": 1,
                    "name": "파일 비고 기준값",
                    "options": [],
                }
            ]
        },
    )

    wd_calculator_session.expire_all()
    reloaded_response = client.get("/api/wdcalculator/notes/categories")
    reloaded_categories = reloaded_response.get_json()["categories"]

    assert reloaded_categories[0]["name"] == "기본 비고"
    assert any(
        option["name"] == "신규 비고 문구"
        for option in reloaded_categories[0]["options"]
    )
