"""주문 목록을 거를 값을 읽고, 한 줄에 보일 값을 고른다."""

from __future__ import annotations

import logging
import copy
import json
import re
from typing import Any

from werkzeug.datastructures import MultiDict

from foms.areas.order_list.queries.listing import page_of_orders
from foms.areas.order_list.schemas import ListFilter
from foms.areas.order_rules.service.display_fields import erp_deposit_amount_from_structured
from foms.areas.order_rules.service.display_names import manager_display_name
from foms.areas.order_rules.service.display_utils import format_options_for_display
from foms.areas.order_rules.service.shared import ensure_dict
from foms.services.auth.partner_scope import partner_mark_name
from foms.services.integrations.naver_commerce.constants import SOURCE_MARKER
from models import Order

logger = logging.getLogger(__name__)

#: 목록 비고칸에 해피콜 상태(부재·콜백) 배지를 보이는 단계. 실측(MEASURE)부터는 숨긴다.
HAPPY_CALL_BADGE_STAGES = frozenset({'RECEIVED', 'HAPPYCALL'})

PER_PAGE = 100

#: 칸마다 따로 거를 수 있는 칸.
FILTERABLE_COLUMNS = (
    'id', 'received_date', 'received_time', 'customer_name', 'phone',
    'address', 'product', 'options', 'notes', 'status',
    'measurement_date', 'measurement_time', 'completion_date', 'manager_name', 'payment_amount',
)


def read_filter(args: MultiDict[str, str], search: str, partner: str) -> ListFilter:
    """주소에 적힌 값으로 거를 것을 정한다. 검색할 때는 단계와 지역을 보지 않고 모두에서 찾는다."""
    status = args.get('status')
    if status == 'MEASURED':  # 옛 주소에 남아 있는 실측 단계 이름
        status = 'MEASURE'
    return ListFilter(
        status=None if search else status,
        region=None if search else args.get('region'),
        search=search,
        columns={name: args[f'filter_{name}'] for name in FILTERABLE_COLUMNS if f'filter_{name}' in args},
        partner=partner,
        page=args.get('page', 1, type=int),
    )


def list_values(db: Any, wanted: ListFilter) -> dict[str, Any]:
    """주문 목록 화면에 넘길 값."""
    total, orders = page_of_orders(db, wanted, PER_PAGE)
    return {
        'orders': [_list_row(order) for order in orders],
        'current_status': wanted.status,
        'search_query': wanted.search,
        'page': wanted.page,
        'total_orders': total,
        'active_column_filters': wanted.columns,
        'current_region': wanted.region,
    }


def empty_list_values() -> dict[str, Any]:
    """주문을 읽지 못했을 때 화면에 넘길 빈 값."""
    return {
        'orders': [],
        'current_status': None,
        'search_query': '',
        'page': 1,
        'total_orders': 0,
        'active_column_filters': {},
        'current_region': None,
    }


def _list_row(order: Order) -> Order:
    """주문을 베껴 화면에 보일 값으로 바꾼다. 원래 주문은 건드리지 않는다."""
    row = copy.deepcopy(order)
    row.display_options = format_options_for_display(order.options)
    document = ensure_dict(order.structured_data) if order.structured_data else {}
    for name, value in _badges(order, document).items():
        setattr(row, name, value)
    if order.is_erp_order and order.structured_data:
        shown = _values_in_document(document)
    else:
        orderer = _extract_orderer_from_options(order.options)
        shown = {'orderer_name': orderer} if orderer else {}
    for name, value in shown.items():
        setattr(row, name, value)
    return row


def _badges(order: Order, document: dict[str, Any]) -> dict[str, Any]:
    """주문 이름과 비고 옆에 붙일 표시. 새 양식이 아닌 주문에도 붙인다."""
    return {
        # 네이버 주문인지는 들어온 곳(source)으로만 가린다. naver_linked 는 들어온 곳이 아니다.
        'channel_source': 'NAVER' if document.get('source') == SOURCE_MARKER else None,
        'partner_name': partner_mark_name(order, document),
        'happy_call': _happy_call(order, document),
    }


def _happy_call(order: Order, document: dict[str, Any]) -> str:
    """해피콜 상태. 접수와 해피콜 단계에서만 보인다."""
    flags, workflow = document.get('flags'), document.get('workflow')
    stage = workflow.get('stage') if isinstance(workflow, dict) else None
    if str(stage or order.status or '').upper() not in HAPPY_CALL_BADGE_STAGES:
        return ''
    return (flags.get('happy_call') or '') if isinstance(flags, dict) else ''


def _values_in_document(document: dict[str, Any]) -> dict[str, Any]:
    """주문 칸 대신 보일 주문서의 값. 주문서에 비어 있는 것은 넣지 않아 주문 칸의 값이 그대로 보인다."""
    parties = document.get('parties') or {}
    customer = parties.get('customer') or {}
    site = document.get('site') or {}
    values = {
        'customer_name': customer.get('name'),
        'phone': customer.get('phone'),
        'address': site.get('address_full') or site.get('address_main'),
        'product': _product_label(document.get('items') or []),
        **_visit_days(document.get('schedule') or {}),
        'manager_name': manager_display_name(document.get('parties')),
        'orderer_name': (parties.get('orderer') or {}).get('name'),
    }
    shown = {name: value for name, value in values.items() if value}
    if 'orderer_name' in shown:
        shown['orderer_name'] = str(shown['orderer_name']).strip()
    deposit = erp_deposit_amount_from_structured(document)
    if deposit is not None:  # 0원도 보인다
        shown['payment_amount'] = deposit
    return shown


def _product_label(items: list[dict[str, Any]]) -> Any:
    """첫 제품 이름. 제품이 여럿이면 뒤에 '외 몇 개'를 붙인다."""
    if not items:
        return None
    name = items[0].get('product_name') or items[0].get('name')
    return f"{name} 외 {len(items) - 1}개" if name and len(items) > 1 else name


def _visit_days(schedule: dict[str, Any]) -> dict[str, Any]:
    measurement = schedule.get('measurement') or {}
    return {
        'measurement_date': measurement.get('date'),
        'measurement_time': measurement.get('time'),
        'scheduled_date': (schedule.get('construction') or {}).get('date'),
    }


def _extract_orderer_from_options(options_str):
    """옛 주문의 옵션에서 발주사를 찾는다. 온라인 옵션 요약에 '발주사 : 이름' 꼴로 적혀 있다."""
    if not options_str:
        return None
    try:
        data = json.loads(options_str) if isinstance(options_str, str) else options_str
        if not isinstance(data, dict):
            return None
        summary = data.get('online_options_summary') or ''
        if not summary:
            return None
        m = re.search(r'발주사\s*:\s*(.+?)(?:\n|$)', summary, re.MULTILINE)
        return m.group(1).strip() if m else None
    except Exception:  # noqa: BLE001 — 옵션을 읽지 못한 주문은 발주사만 비우고 목록은 보인다
        logger.info("옵션에서 발주사를 읽지 못해 비워 둔다", exc_info=True)  # 온라인 옵션은 보통 글이라 목록 줄마다 올 수 있어 info 로만 적는다
        return None
