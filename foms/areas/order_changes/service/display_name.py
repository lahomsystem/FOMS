"""주문을 사람이 알아볼 이름으로 부른다."""

from __future__ import annotations

from typing import Any

#: 시험 삼아 넣던 때의 이름. 손님 이름으로 보지 않는다.
_GENERIC_NAMES = frozenset({'erp beta', 'erp_beta', 'beta'})


def get_order_display_name(order: Any) -> str:
    """손님 이름이 적힐 만한 자리를 차례로 보고 처음 나온 이름을 준다. 없으면 주문 번호로 부른다."""
    if not order:
        return ''
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    for candidate in [*_party_names(sd), *_older_names(sd), order.customer_name]:
        name = _clean_text(candidate)
        if name:
            return name
    return f'주문 #{order.id}'


def _clean_text(value: Any) -> str:
    """앞뒤 빈칸을 뗀 이름. 이름으로 볼 수 없으면 빈 글자."""
    text = '' if value is None else str(value).strip()
    return '' if text.lower() in _GENERIC_NAMES else text


def _part(holder: dict[str, Any], key: str) -> dict[str, Any]:
    """안쪽 묶음을 꺼낸다. 묶음이 아니면 빈 것을 준다."""
    value = holder.get(key)
    return value if isinstance(value, dict) else {}


def _party_names(sd: dict[str, Any]) -> list[Any]:
    """주문에 얽힌 사람들의 이름."""
    parties = _part(sd, 'parties')
    customer = _part(parties, 'customer')
    return [
        customer.get('name'),
        customer.get('customer_name'),
        # 발주사는 여러 주문이 같으니 주문한 사람을 먼저 본다
        _part(parties, 'buyer').get('name'),
        _part(parties, 'orderer').get('name'),
        _part(parties, 'manager').get('name'),
    ]


def _older_names(sd: dict[str, Any]) -> list[Any]:
    """예전 주문이 이름을 적던 자리."""
    customer = _part(sd, 'customer')
    return [
        customer.get('name'),
        customer.get('customer_name'),
        _part(sd, 'orderer').get('name'),
        _part(sd, 'contact').get('name'),
        sd.get('client_name'),
        sd.get('client'),
        sd.get('name'),
        sd.get('customer'),
        sd.get('customer_name'),
        sd.get('orderer_name'),
        _part(sd, 'order').get('customer_name'),
    ]
