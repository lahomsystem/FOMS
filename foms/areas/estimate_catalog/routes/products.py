"""제품을 읽고 저장하고 지우는 주소."""

import logging

from flask import jsonify, request

from foms.areas.estimate_catalog.queries.settings import load_products, save_products
from foms.areas.estimate_catalog.routes.audit import _audit_catalog
from foms.core.auth import login_required

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


@login_required
def api_wdcalculator_get_products():
    products = load_products()
    return jsonify({'success': True, 'products': products})


@login_required
def api_wdcalculator_save_product():
    try:
        data = request.get_json()
        products = load_products()
        product_id = data.get('id')
        if product_id:
            for i, product in enumerate(products):
                if product['id'] == product_id:
                    products[i] = data
                    break
        else:
            new_id = max([p['id'] for p in products], default=0) + 1
            data['id'] = new_id
            products.append(data)
        if save_products(products):
            _audit_catalog("product", False, item_id=data.get('id'), name=data.get('name'))
            return jsonify({'success': True, 'message': '제품이 저장되었습니다.'})
        return jsonify({'success': False, 'message': '제품 저장에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


@login_required
def api_wdcalculator_delete_product(product_id):
    try:
        products = [p for p in load_products() if p['id'] != product_id]
        if save_products(products):
            _audit_catalog("product", True, item_id=product_id)
            return jsonify({'success': True, 'message': '제품이 삭제되었습니다.'})
        return jsonify({'success': False, 'message': '제품 삭제에 실패했습니다.'})
    except Exception:
        logger.exception("WDC 설정/견적 요청 처리 실패")
        return jsonify({'success': False, 'message': '요청 처리 중 오류가 발생했습니다.'})


NEW_VIEWS = {
    "wdcalculator.api_wdcalculator_get_products": api_wdcalculator_get_products,
    "wdcalculator.api_wdcalculator_save_product": api_wdcalculator_save_product,
    "wdcalculator.api_wdcalculator_delete_product": api_wdcalculator_delete_product,
}
