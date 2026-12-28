"""고객에게 보여 줄 견적 사본을 만든다."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from foms.areas.share.schemas.token import (
    SNAPSHOT_MAX_BYTES,
    SNAPSHOT_TOO_LARGE_MSG,
    SnapshotTooLargeError,
    SNAPSHOT_ITEM_KEYS,
)
from foms.core.clock import get_today_kst
from foms.services.estimate_service import extract_estimate_data_from_order
from foms.services.orders.estimate_defaults import resolve_estimate_company_info, resolve_estimate_payment_info
from models import Order


#: 고객에게 보여 주는 회사 정보 칸.
_COMPANY_KEYS = ('name', 'ceo', 'business_number', 'address', 'industry', 'phone', 'customer_center', 'website')
_ACCOUNT_KEYS = ('bank', 'account', 'holder')


def _dicts(rows: Any) -> list[dict[str, Any]]:
    """목록에서 모양이 맞는 줄만 고른다."""
    return [row for row in (rows or []) if isinstance(row, dict)]


def _texts(source: Mapping[str, Any], keys: Iterable[str]) -> dict[str, Any]:
    """적어 둔 칸만 옮긴다. 비어 있으면 빈 글자로 둔다."""
    return {key: source.get(key) or '' for key in keys}


def _amount(data: Mapping[str, Any], key: str) -> int:
    """금액 한 칸. 비어 있으면 0원이다."""
    return int(data.get(key) or 0)


def build_estimate_snapshot(order: Order) -> dict[str, Any]:
    """고객에게 보여 줄 견적을 정해 둔 칸만 골라 새로 만든다.

    회사 정보와 계좌는 주문의 발주사에 맞는 한 벌만 담는다. 다른 브랜드의 계좌와 회사 안에서만 쓰는
    표시는 담지 않는다.

    Args:
        order: 살아 있는 것을 확인한 주문.

    Returns:
        고객 화면이 그대로 그리는 견적.

    Raises:
        SnapshotTooLargeError: 담은 크기가 ``SNAPSHOT_MAX_BYTES`` 를 넘을 때.
    """
    data = extract_estimate_data_from_order(order)
    factory2 = bool(data.get('factory2'))
    company = resolve_estimate_company_info(factory2)
    payment = resolve_estimate_payment_info(factory2)
    snapshot: dict[str, Any] = {
        'snapshot_version': 1,
        'issued_date': get_today_kst().strftime('%Y-%m-%d'),
        **_texts(data, ('customer_name', 'customer_phone', 'site_address')),
        'construction_date': data.get('construction_date'),
        **_texts(data, ('manager_name', 'manager_phone')),
        'items': [{key: item.get(key) for key in SNAPSHOT_ITEM_KEYS} for item in _dicts(data.get('items'))],
        'items_subtotal': _amount(data, 'items_subtotal'),
        'free_input_lines': [
            {'label': str(row.get('label') or ''), 'amount': _amount(row, 'amount')}
            for row in _dicts(data.get('free_input_lines'))
        ],
        **{key: _amount(data, key) for key in (
            'free_input_amount', 'shipping_price', 'discount_amount', 'deposit_amount', 'balance_amount')},
        'company_info': _texts(company, _COMPANY_KEYS),
        'payment_info': {
            'notice': payment.get('notice') or '',
            'accounts': [_texts(account, _ACCOUNT_KEYS) for account in _dicts(payment.get('accounts'))],
        },
    }
    size = len(json.dumps(snapshot, ensure_ascii=False).encode('utf-8'))
    if size > SNAPSHOT_MAX_BYTES:
        raise SnapshotTooLargeError(SNAPSHOT_TOO_LARGE_MSG)
    return snapshot
