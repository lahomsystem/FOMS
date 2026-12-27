"""견적에 이을 주문 한 건을 화면에 보낼 값으로 만든다."""
from __future__ import annotations

from typing import Any

from foms.areas.estimate.queries.orders import orders_named
from foms.services.erp_display import _ensure_dict, _normalize_for_search
from models import Order

_NO_ADDRESS = "-"


def matching_orders(name: str, filters: list[Any]) -> list[dict[str, Any]]:
    """고객명으로 찾은 주문. 화면에 보일 이름에 그 글이 없으면 뺀다. 주문 줄의 옛 이름으로 걸린 것이다."""
    needle = _normalize_for_search(name).lower()
    found = [order_choice(order) for order in orders_named(name, filters)]
    return [order for order in found if needle in _normalize_for_search(order["customer_name"]).lower()]


def order_choice(order: Order) -> dict[str, Any]:
    """주문을 고르는 목록의 한 줄. ERP 주문은 주문 문서의 값이 먼저다."""
    document = _ensure_dict(order.structured_data) if order.is_erp_order else {}
    customer = _part(document.get("parties"), "customer")
    return {
        "id": order.id,
        "customer_name": _text(customer, "name") or order.customer_name,
        "phone": _text(customer, "phone") or order.phone,
        "address": _site_address(document.get("site")) or order.address,
        "product": _product_label(document.get("items")) or order.product,
        "status": order.status,
        "received_date": order.received_date or None,
    }


def order_payment(order: Order) -> dict[str, Any]:
    """견적에서 뺄 돈. ERP 주문은 예약금, 옛 주문은 선 결제 금액이다."""
    amount = _paid_before(order)
    return {
        "amount": amount,
        "payment_amount": amount,
        "deposit_amount": amount if order.is_erp_order else 0,
        "label": "예약금(선금)" if order.is_erp_order else "선 결제 금액",
    }


def _paid_before(order: Order) -> int:
    document = _ensure_dict(order.structured_data) if order.is_erp_order else {}
    for key in ("payment", "payments"):
        payment = document.get(key)
        deposit = _amount(payment.get("deposit")) if isinstance(payment, dict) else 0
        if deposit > 0:
            return deposit
    return _amount(order.payment_amount)


def _amount(value: Any) -> int:
    """'50만' 처럼 섞여 적힌 값에서는 숫자만 모아 읽는다."""
    if isinstance(value, dict):
        return _amount(value.get("amount") or value.get("raw"))
    if isinstance(value, (int, float)):
        return max(0, int(value))
    digits = "".join(char for char in str(value or "") if char.isdigit())
    return int(digits) if digits else 0


def _site_address(site: Any) -> str:
    if not isinstance(site, dict):
        return ""
    whole, main, detail = (_text(site, key) for key in ("address_full", "address_main", "address_detail"))
    if whole and whole != _NO_ADDRESS:
        return whole
    return f"{main} {detail}" if main and detail and detail != _NO_ADDRESS else main


def _product_label(items: Any) -> str:
    """첫 제품 이름. 둘 이상이면 '외 N개'를 붙인다."""
    rows = [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []
    names = [name for name in ((row.get("product_name") or row.get("name") or "").strip() for row in rows) if name]
    return f"{names[0]} 외 {len(names) - 1}개" if len(names) > 1 else "".join(names)


def _part(value: Any, key: str) -> dict[str, Any]:
    return (value.get(key) or {}) if isinstance(value, dict) else {}


def _text(values: dict[str, Any], key: str) -> str:
    return (values.get(key) or "").strip()
