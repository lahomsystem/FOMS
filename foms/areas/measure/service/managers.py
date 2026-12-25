"""줄마다 담당 이름을 정하고, 담당으로 거르고 줄 세운다."""

from __future__ import annotations

from foms.services.erp_display import normalize_manager_name
from foms.services.orders.manager_names import order_manager_match_names


def _manager_name_for_sort(order):
    """정렬·필터에 쓰는 담당자 이름(ERP 주문은 structured_data 의 담당 우선)."""
    if order.is_erp_order and order.structured_data:
        sd = order.structured_data
        erp_manager = normalize_manager_name(
            (sd.get('parties') or {}).get('manager'),
            order.manager_name,
        )
        if erp_manager:
            return erp_manager
    return order.manager_name or ''


def only_manager(rows: list, manager_filter: str) -> list:
    """고른 담당의 줄만 남긴다. 대표가 아닌 담당으로 걸러도 그 주문이 나온다."""
    if not manager_filter:
        return rows
    key = manager_filter.strip().lower()
    return [
        order for order in rows
        if (_manager_name_for_sort(order) or '').strip().lower() == key
        or key in order_manager_match_names(order.structured_data, order.manager_name)
    ]


def _build_measurement_manager_options(_settings) -> list:
    """출고 설정의 실측 담당 목록을 이름 중복 없이 {name, sort_order} 로 만든다."""
    measurement_manager_options = []
    measurement_manager_seen = set()
    for mm in (_settings.get('measurement_manager') or []):
        if isinstance(mm, dict):
            name = str(mm.get('name') or '').strip()
            sort_order = mm.get('sort_order', 999)
        else:
            name = str(mm or '').strip()
            sort_order = 999
        if not name:
            continue
        key = name.lower()
        if key in measurement_manager_seen:
            continue
        measurement_manager_seen.add(key)
        measurement_manager_options.append({
            'name': name,
            'sort_order': sort_order,
        })
    return measurement_manager_options


def _sort_rows_by_manager(rows, measurement_manager_options) -> None:
    """담당 정렬 순서(설정) → 이름 → 주문 id 순으로 rows 를 제자리 정렬한다."""
    _mm_sort_map = {
        option['name'].strip().lower(): option.get('sort_order', 999)
        for option in measurement_manager_options
    }

    def _manager_sort_key(order):
        name = _manager_name_for_sort(order)
        key = (name or '').strip().lower()
        sort_order = _mm_sort_map.get(key, 999)
        return (sort_order, name or 'ZZZ', order.id)

    rows.sort(key=_manager_sort_key)
