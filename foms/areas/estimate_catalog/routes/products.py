"""제품을 읽고 저장하고 지우는 주소."""
from __future__ import annotations

from flask import Response, jsonify, request

from foms.areas.estimate_catalog.queries.settings import load_products, lock_catalog, save_products
from foms.areas.estimate_catalog.routes.answers import catalog_change, record_change, refused, saved
from foms.core.auth import login_required


@login_required
def api_wdcalculator_get_products() -> Response:
    """모든 제품. 주문 화면도 부른다."""
    return jsonify({"success": True, "products": load_products()})


@login_required
@catalog_change
def api_wdcalculator_save_product() -> Response:
    """번호가 있으면 그 제품을 보낸 값으로 바꾸고, 없으면 새로 더한다."""
    lock_catalog()
    sent, products = request.get_json(), load_products()
    product_id = sent.get("id")
    if product_id:
        position = next((i for i, product in enumerate(products) if product["id"] == product_id), None)
        if position is not None:
            products[position] = sent
    else:
        sent["id"] = max([product["id"] for product in products], default=0) + 1
        products.append(sent)
    if not save_products(products):
        return refused("제품 저장에 실패했습니다.")
    record_change("product", item_id=sent["id"], name=sent.get("name"))
    return saved("제품이 저장되었습니다.")


@login_required
@catalog_change
def api_wdcalculator_delete_product(product_id: int) -> Response:
    """제품을 지운다. 없는 번호여도 지웠다고 답한다."""
    lock_catalog()
    if not save_products([product for product in load_products() if product["id"] != product_id]):
        return refused("제품 삭제에 실패했습니다.")
    record_change("product", deleted=True, item_id=product_id)
    return saved("제품이 삭제되었습니다.")


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_products": api_wdcalculator_get_products,
    "wdcalculator.api_wdcalculator_save_product": api_wdcalculator_save_product,
    "wdcalculator.api_wdcalculator_delete_product": api_wdcalculator_delete_product,
}
