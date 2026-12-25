"""고객에게 보여 줄 견적 사본을 만든다."""

from __future__ import annotations

import json
from typing import Any

from foms.areas.share.schemas.token import (
    SNAPSHOT_MAX_BYTES,
    SNAPSHOT_TOO_LARGE_MSG,
    SnapshotTooLargeError,
    _SNAPSHOT_ITEM_KEYS,
)
from foms.core.clock import get_today_kst
from foms.services.estimate_service import extract_estimate_data_from_order
from foms.services.orders.estimate_defaults import resolve_estimate_company_info, resolve_estimate_payment_info
from models import Order


def build_estimate_snapshot(order: Order) -> dict[str, Any]:
    """견적 공유용 **동결 스냅샷**을 화이트리스트로 구성한다(D5·D6).

    렌더 SSOT(:func:`extract_estimate_data_from_order`)에서 허용 필드만 **새 dict 로
    복사**한다 — 차단 대상(타 브랜드 계좌·factory2/is_lahom 내부 플래그·variants)은
    키 자체가 존재하지 않는다. 계좌·공급자 정보는 발주사 판정(factory2)에 따른
    **해당 브랜드 1벌만** 담는다.

    Args:
        order: 대상 주문(활성 검증은 호출자 소관).

    Returns:
        스냅샷 dict(snapshot_version=1). 열람(T7)은 이 dict 만 렌더한다.

    Raises:
        SnapshotTooLargeError: 직렬화가 ``SNAPSHOT_MAX_BYTES`` 를 넘을 때.
    """

    data = extract_estimate_data_from_order(order)
    factory2 = bool(data.get('factory2'))
    company = resolve_estimate_company_info(factory2)
    payment = resolve_estimate_payment_info(factory2)

    items = []
    for item in data.get('items') or []:
        if not isinstance(item, dict):
            continue
        items.append({key: item.get(key) for key in _SNAPSHOT_ITEM_KEYS})

    snapshot: dict[str, Any] = {
        'snapshot_version': 1,
        'issued_date': get_today_kst().strftime('%Y-%m-%d'),
        'customer_name': data.get('customer_name') or '',
        'customer_phone': data.get('customer_phone') or '',
        'site_address': data.get('site_address') or '',
        'construction_date': data.get('construction_date'),
        'manager_name': data.get('manager_name') or '',
        'manager_phone': data.get('manager_phone') or '',
        'items': items,
        'items_subtotal': int(data.get('items_subtotal') or 0),
        'free_input_lines': [
            {'label': str(row.get('label') or ''), 'amount': int(row.get('amount') or 0)}
            for row in (data.get('free_input_lines') or [])
            if isinstance(row, dict)
        ],
        'free_input_amount': int(data.get('free_input_amount') or 0),
        'shipping_price': int(data.get('shipping_price') or 0),
        'discount_amount': int(data.get('discount_amount') or 0),
        'deposit_amount': int(data.get('deposit_amount') or 0),
        'balance_amount': int(data.get('balance_amount') or 0),
        'company_info': {
            'name': company.get('name') or '',
            'ceo': company.get('ceo') or '',
            'business_number': company.get('business_number') or '',
            'address': company.get('address') or '',
            'industry': company.get('industry') or '',
            'phone': company.get('phone') or '',
            'customer_center': company.get('customer_center') or '',
            'website': company.get('website') or '',
        },
        'payment_info': {
            'notice': payment.get('notice') or '',
            'accounts': [
                {'bank': acc.get('bank') or '', 'account': acc.get('account') or '',
                 'holder': acc.get('holder') or ''}
                for acc in (payment.get('accounts') or [])
                if isinstance(acc, dict)
            ],
        },
    }
    size = len(json.dumps(snapshot, ensure_ascii=False).encode('utf-8'))
    if size > SNAPSHOT_MAX_BYTES:
        raise SnapshotTooLargeError(SNAPSHOT_TOO_LARGE_MSG)
    return snapshot
