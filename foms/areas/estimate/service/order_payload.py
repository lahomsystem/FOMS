"""견적에 이을 주문 한 건을 화면에 보낼 값으로 만든다."""

from foms.services.erp_display import _ensure_dict


def _first_erp_product_label(items):
    if not isinstance(items, list):
        return ''
    product_names = []
    for item in items:
        if not isinstance(item, dict):
            continue
        product_name = (item.get('product_name') or item.get('name') or '').strip()
        if product_name:
            product_names.append(product_name)
    if not product_names:
        return ''
    if len(product_names) == 1:
        return product_names[0]
    return f"{product_names[0]} 외 {len(product_names) - 1}개"


def _parse_order_payment_amount(value):
    if value is None:
        return 0
    if isinstance(value, dict):
        return _parse_order_payment_amount(value.get('amount') or value.get('raw'))
    if isinstance(value, (int, float)):
        return max(0, int(value))

    digits = ''.join(ch for ch in str(value) if ch.isdigit())
    return int(digits) if digits else 0


def _extract_order_payment_amount(order):
    """Return the prepaid/deposit amount used by matched WD estimates."""
    if getattr(order, 'is_erp_order', False):
        structured_data = _ensure_dict(order.structured_data)
        for payment_key in ('payment', 'payments'):
            payment_data = structured_data.get(payment_key) or {}
            if not isinstance(payment_data, dict):
                continue
            amount = _parse_order_payment_amount(payment_data.get('deposit'))
            if amount > 0:
                return amount

    return _parse_order_payment_amount(getattr(order, 'payment_amount', 0))


def _build_order_payment_payload(order):
    amount = _extract_order_payment_amount(order)
    is_erp_order = bool(getattr(order, 'is_erp_order', False))
    return {
        'amount': amount,
        'payment_amount': amount,
        'deposit_amount': amount if is_erp_order else 0,
        'label': '예약금(선금)' if is_erp_order else '선 결제 금액',
    }


def _build_order_match_payload(order):
    """Return the display payload WDCalculator uses to choose an order."""
    customer_name = order.customer_name
    phone = order.phone
    address = order.address
    product = order.product

    if getattr(order, 'is_erp_order', False):
        structured_data = _ensure_dict(order.structured_data)
        parties = structured_data.get('parties') or {}
        customer = (parties.get('customer') or {}) if isinstance(parties, dict) else {}
        site = structured_data.get('site') or {}

        erp_customer_name = (customer.get('name') or '').strip()
        if erp_customer_name:
            customer_name = erp_customer_name

        erp_phone = (customer.get('phone') or '').strip()
        if erp_phone:
            phone = erp_phone

        address_full = (site.get('address_full') or '').strip() if isinstance(site, dict) else ''
        address_main = (site.get('address_main') or '').strip() if isinstance(site, dict) else ''
        address_detail = (site.get('address_detail') or '').strip() if isinstance(site, dict) else ''
        if address_full and address_full != '-':
            address = address_full
        elif address_main:
            address = f"{address_main} {address_detail}".strip() if address_detail and address_detail != '-' else address_main

        erp_product = _first_erp_product_label(structured_data.get('items') or [])
        if erp_product:
            product = erp_product

    return {
        'id': order.id,
        'customer_name': customer_name,
        'phone': phone,
        'address': address,
        'product': product,
        'status': order.status,
        'received_date': order.received_date if order.received_date else None,
    }
