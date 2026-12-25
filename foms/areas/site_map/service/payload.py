"""주문 한 건을 지도 핀 하나에 들어갈 값으로 만든다."""

from foms.areas.site_map.schemas.map_filters import _format_map_date
from foms.areas.site_map.service.order_fields import order_coords, read_order_fields
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _normalize_for_search
from foms.services.geocode_helpers import extract_address_from_order
from foms.services.geocode_retry import canonicalize_status, should_retry_geocode
from foms.services.orders.manager_names import order_manager_label


def _read_map_address(site):
    """현장 칸에서 주소를 고른다. 전체 주소가 없으면 기본 주소에 상세 주소를 붙인다."""
    full = site.get('address_full')
    main = site.get('address_main')
    detail = site.get('address_detail')
    if full and full.strip() and full != '-':
        return full.strip()
    if not (main and main.strip()):
        return None
    if detail and detail.strip() and detail != '-':
        return f"{main.strip()} {detail.strip()}"
    return main.strip()


def _extract_map_order_display(order):
    """핀과 목록에 보일 값. 담당이 여럿이면 모두 적어, 담당으로 거를 때 누구 이름으로도 찾게 한다."""
    display = read_order_fields(order, _read_map_address)
    if order.is_erp_order and order.structured_data:
        label = order_manager_label(order.structured_data)
        if len(label.split(', ')) > 1:
            display['manager_name'] = label
    return display


def _order_matches_map_filters(order, display, *, manager_filter='', search_query=''):
    if manager_filter:
        manager_name_str = str(display['manager_name'] or '')
        if manager_filter.lower() not in manager_name_str.lower():
            return False

    if not search_query:
        return True

    search_lower = _normalize_for_search(search_query).lower()
    searchable_parts = [
        str(order.id),
        display['address'],
        order.address,
        display['customer_name'],
        display['product'],
        order.notes,
        display['manager_name'],
    ]
    if order.is_erp_order and order.structured_data:
        site = (order.structured_data.get('site') or {})
        searchable_parts.extend([
            site.get('address_full'),
            site.get('address_main'),
            site.get('address_detail'),
            site.get('address_note'),
        ])

    searchable = _normalize_for_search(' '.join(
        str(p).strip() for p in searchable_parts if p
    )).lower()
    return bool(searchable and search_lower in searchable)


def _geocode_state(order, *, enqueue_missing, now):
    """(화면에 보일 좌표 상태, 좌표 찾기를 새로 맡길지). 저장된 상태보다 좌표가 있는지를 먼저 본다."""
    if order_coords(order):
        return 'success', False
    address = extract_address_from_order(order)
    if (
        enqueue_missing
        and address
        and address.strip()
        and address.strip() != '-'
        and should_retry_geocode(order, now=now)
    ):
        return 'pending', True
    # 화면에는 찾음(success) · 찾는 중(pending) · 못 찾음(failed) 셋만 있다.
    return canonicalize_status(getattr(order, 'geocode_status', None)) or 'failed', False


def _row_head(order, display):
    """목록 줄과 핀이 함께 쓰는 앞부분."""
    return {
        'id': order.id,
        'customer_name': display['customer_name'],
        'phone': display['phone'],
        'address': display['address'],
        'product': display['product'],
        'status': order.status,
        'received_date': _format_map_date(order.received_date),
    }


def _order_row(order, display, geocode_status):
    """목록 한 줄."""
    return {
        **_row_head(order, display),
        'measurement_date': _format_map_date(display['measurement_date']),
        'measurement_time': display.get('measurement_time'),
        'scheduled_date': _format_map_date(display['scheduled_date']),
        'completion_date': _format_map_date(order.completion_date),
        'manager_name': display['manager_name'],
        'notes': order.notes or '-',
        'conversion_status': geocode_status,
    }


def _pin_row(order, display, geocode_status, coords):
    """핀 하나."""
    return {
        **_row_head(order, display),
        'measurement_time': display.get('measurement_time'),
        'latitude': float(coords[0]),
        'longitude': float(coords[1]),
        'conversion_status': geocode_status,
    }


def _build_map_payload(orders, *, manager_filter='', search_query='', enqueue_missing=False, result_limit=None):
    """주문을 거르며 목록 · 핀 · 좌표를 찾을 주문으로 나눈다."""
    map_data = []
    orders_list = []
    skipped_no_coords = 0
    to_geocode = []
    now = now_utc_naive()

    for order in orders:
        display = _extract_map_order_display(order)
        if not _order_matches_map_filters(
            order,
            display,
            manager_filter=manager_filter,
            search_query=search_query,
        ):
            continue
        if result_limit and len(orders_list) >= result_limit:
            break

        geocode_status, wanted = _geocode_state(order, enqueue_missing=enqueue_missing, now=now)
        if wanted:
            to_geocode.append(order)
        orders_list.append(_order_row(order, display, geocode_status))
        coords = order_coords(order)
        if coords:
            map_data.append(_pin_row(order, display, geocode_status, coords))
        else:
            skipped_no_coords += 1

    return {
        'map_data': map_data,
        'orders': orders_list,
        'skipped_no_coords': skipped_no_coords,
        'to_geocode': to_geocode,
    }
