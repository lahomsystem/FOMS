"""AS 화면을 열었을 때 다른 탭이나 지도로 넘겨야 하는지 정한다.

넘길 주소는 이름과 값의 묶음으로 돌려준다. 묶음의 차례가 곧 주소에 적히는 차례다.
"""

from __future__ import annotations

from typing import Any

from foms.areas.as_board.queries.page_search import pick_order, preview_search
from foms.areas.as_board.queries.tabs import AS_INCOMPLETE_BUCKET_KEYS
from foms.areas.as_board.schemas.page_values import PageAsk
from foms.services.erp_display import _ensure_dict
from foms.services.notifications.open_path import ALERT_ENTRY_PARAM
from models import Order


def _is_sales_delivery_search(compact_q):
    """영업/택배 전용 검색어인지 판별."""
    return (compact_q or '').replace('/', '') == '영업택배'


def _order_is_sales_delivery(order):
    """주문이 영업/택배 탭 소속인지 판별."""
    sd = _ensure_dict(getattr(order, 'structured_data', None))
    shipment = sd.get('shipment') or {}
    return shipment.get('sales_delivery') is True


def _erp_as_tab_for_order(order):
    """주문이 기본적으로 속해야 하는 AS 상태 탭 계산."""
    if order.status == 'AS_COMPLETED' and order.as_completed_date not in (None, ''):
        return 'completed'
    if _order_is_sales_delivery(order):
        return 'sales_delivery'
    return 'incomplete'


def map_address(bucket: str | None) -> dict[str, str]:
    """AS 지도로 넘길 값. 지도는 날짜와 상관없이 미완료를 모두 보여 주므로, 고른 묶음만 싣는다."""
    name = (bucket or '').strip()
    return {'dashboard': 'as', **({'bucket': name} if name in AS_INCOMPLETE_BUCKET_KEYS else {})}


def _only_order_named(base_query: Any, search_q: str, *, dialect_name: str) -> Order | None:
    """고객명이 검색어와 똑같은 주문이 하나이고, 전체 검색에도 그 주문만 걸릴 때 그 주문."""
    found, named = preview_search(base_query, search_q, dialect_name=dialect_name)
    if len(named) == 1 and len(found) == 1 and named[0].id == found[0].id:
        return named[0]
    return None


def _move_for_search(base_query: Any, ask: PageAsk, *, mine: str, dialect_name: str) -> dict[str, Any] | None:
    """검색어만 보고 넘길 곳. '영업/택배' 는 그 탭으로, 한 사람만 걸리는 이름은 그 주문으로 넘긴다."""
    if _is_sales_delivery_search(ask.compact_q):
        return {'tab': 'sales_delivery', 'status': '', 'q': '', 'sort_dir': ask.sort_dir_asked, 'mine': mine}
    order = _only_order_named(base_query, ask.filters.search_q, dialect_name=dialect_name)
    if order is None:
        return None
    return {
        'tab': _erp_as_tab_for_order(order),
        'status': order.status or '',
        'billing': ask.filters.billing,
        'q': ask.filters.search_q,
        'sort_dir': ask.sort_dir_asked,
        'mine': mine,
        'focus_order': order.id,
    }


def _move_to_focus(base_query: Any, ask: PageAsk, focus_order_id: int, *, mine: str) -> dict[str, Any] | None:
    """짚어서 온 주문이 다른 탭에 있으면 그 탭으로 넘긴다. 알림으로 왔으면 그 표시를 지닌다."""
    order = pick_order(base_query, focus_order_id).first()
    if order is None or ask.filters.tab == (tab := _erp_as_tab_for_order(order)):
        return None
    return {
        'tab': tab,
        'status': ask.filters.status_filter,
        'billing': ask.filters.billing,
        'q': ask.filters.search_q,
        'sort_dir': ask.sort_dir_asked,
        'mine': mine,
        'focus_order': focus_order_id,
        **({ALERT_ENTRY_PARAM: '1'} if ask.from_alert else {}),
    }


def find_move(base_query: Any, ask: PageAsk, *, mine_only: bool, dialect_name: str) -> dict[str, Any] | None:
    """AS 화면의 다른 주소로 넘겨야 하면 그 주소에 붙일 값, 아니면 None."""
    mine = '1' if mine_only else ''
    if ask.compact_q and ask.focus_order_id is None:
        return _move_for_search(base_query, ask, mine=mine, dialect_name=dialect_name)
    if ask.focus_order_id:
        return _move_to_focus(base_query, ask, ask.focus_order_id, mine=mine)
    return None
