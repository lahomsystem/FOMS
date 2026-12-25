"""실측 지도 한 벌(핀 · 겹친 자리 · 담당 색)을 만든다."""

from collections import Counter

from foms.areas.site_map.service.order_fields import read_order_fields
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.geocode_helpers import extract_address_from_order
from foms.services.geocode_retry import canonicalize_status
from foms.services.measurement_manager_colors import (
    build_measurement_manager_color_map,
    resolve_measurement_manager_color,
)
from foms.services.orders.as_availability import as_availability_label, get_as_availability


def _read_snapshot_address(site):
    """현장 칸에서 주소를 고른다. 전체 주소가 없으면 기본 주소에 상세 주소를 붙인다."""
    full = str(site.get('address_full') or '').strip()
    if full and full != '-':
        return full
    if not site.get('address_main'):
        return None
    main = str(site['address_main']).strip()
    detail = (site.get('address_detail') or '').strip()
    return f"{main} {detail}" if detail and detail != '-' else main


def _extract_order_display_fields(order):
    """Order에서 목록/지도 표시용 필드 추출."""
    fields = read_order_fields(order, _read_snapshot_address)
    fields['address_to_use'] = fields.pop('address')
    return fields


def _canonicalize_geocode_status(order, lat, lng, has_address):
    """DB geocode_status를 success|pending|failed 3상태로 정규화.

    ``address_error``(주소가 조회되지 않는 건, GEO-FAILKIND-01)는 ``failed`` 로 접는다 —
    화면 배지·필터가 아는 값은 3개뿐이고, 사용자에게 필요한 안내도 같다("주소 오류").
    """
    raw = canonicalize_status(getattr(order, 'geocode_status', None))
    if raw in ('success', 'pending', 'failed'):
        return raw
    if lat is not None and lng is not None:
        return 'success'
    # 주소 있으나 좌표 없음: pending(변환 중)만 노란색, NULL/기타는 failed(분홍색)
    if has_address and raw == 'pending':
        return 'pending'
    return 'failed'  # geocode_status NULL 등 → 좌표 변환 실패로 간주


def _format_date(val):
    """날짜를 YYYY-MM-DD 문자열로."""
    if val is None:
        return None
    if isinstance(val, str):
        return val
    if hasattr(val, 'strftime'):
        return val.strftime('%Y-%m-%d')
    return str(val)


def _normalize_location_key(value):
    """Normalize grouping keys for duplicate metadata."""
    if value is None:
        return ''
    text = str(value).strip()
    if not text:
        return ''
    return ' '.join(text.split())


def _duplicate_location_key(lat, lng):
    if lat is None or lng is None:
        return ''
    try:
        return f"{round(float(lat), 8):.8f},{round(float(lng), 8):.8f}"
    except (TypeError, ValueError):
        return ''


def _annotate_duplicate_groups(items, *, key_fn, group_prefix, hint_field='marker_render_hint'):
    """Attach duplicate-group metadata to snapshot rows."""
    groups = {}
    for index, item in enumerate(items):
        group_key = _normalize_location_key(key_fn(item))
        if not group_key:
            continue
        groups.setdefault(group_key, []).append(index)

    for group_key, indices in groups.items():
        group_size = len(indices)
        for position, item_index in enumerate(indices, start=1):
            item = items[item_index]
            item[f'{group_prefix}_group_key'] = group_key
            item[f'{group_prefix}_group_size'] = group_size
            item[f'{group_prefix}_group_index'] = position
            item[f'is_{group_prefix}'] = group_size > 1
            if group_size > 1:
                item[hint_field] = 'pastel_pink'
            elif hint_field not in item:
                item[hint_field] = 'status'


def _annotate_marker_metadata(orders_list, markers):
    """Attach duplicate location and duplicate address metadata."""
    _annotate_duplicate_groups(
        orders_list,
        key_fn=lambda item: _duplicate_location_key(item.get('latitude'), item.get('longitude')),
        group_prefix='duplicate_location',
    )
    _annotate_duplicate_groups(
        markers,
        key_fn=lambda item: _duplicate_location_key(item.get('latitude'), item.get('longitude')),
        group_prefix='duplicate_location',
    )

    _annotate_duplicate_groups(
        orders_list,
        key_fn=lambda item: item.get('address'),
        group_prefix='duplicate_address',
    )
    _annotate_duplicate_groups(
        markers,
        key_fn=lambda item: item.get('address'),
        group_prefix='duplicate_address',
    )

    for item in list(orders_list) + list(markers):
        if item.get('is_duplicate_location') or item.get('is_duplicate_address'):
            item['marker_render_hint'] = 'pastel_pink'
        else:
            item.setdefault('marker_render_hint', 'status')


def _prepare_order(order):
    """주문 한 건에서 보일 값과 좌표 상태를 읽어 둔다."""
    ctx = _extract_order_display_fields(order)
    lat = getattr(order, 'lat', None)
    lng = getattr(order, 'lng', None)
    addr = extract_address_from_order(order)
    has_address = bool(addr and addr.strip() and addr.strip() != '-')
    return {
        'order': order,
        'ctx': ctx,
        'lat': lat,
        'lng': lng,
        'conversion_status': _canonicalize_geocode_status(order, lat, lng, has_address),
    }


def _manager_matches(item, manager_filter):
    """담당 이름에 찾는 글이 들어 있는지. 찾는 글이 없으면 모두 맞다."""
    if not manager_filter:
        return True
    return manager_filter.lower() in str(item['ctx']['manager_name'] or '').lower()


def _manager_colors(prepared, options):
    """담당마다 핀 색을 정한다. 담당 목록을 받지 않았으면 설정에서 읽는다."""
    if options is None:
        options = load_erp_shipment_settings().get('measurement_manager') or []
    return build_measurement_manager_color_map(
        [{'manager_name': item['ctx']['manager_name'], 'order_id': item['order'].id} for item in prepared],
        options,
    )


def _color_and_visit_cells(item, manager_color_map):
    """목록 줄과 핀 끝에 똑같이 붙는 담당 색과 AS 방문 가능 시간."""
    color = resolve_measurement_manager_color(item['ctx']['manager_name'], manager_color_map)
    avail = get_as_availability(getattr(item['order'], 'structured_data', None))
    return {
        'manager_bg_color': color['background'],
        'manager_bg_source': color['source'],
        'manager_text_color': color['text'],
        'as_availability': avail,
        'as_availability_label': as_availability_label(avail),
    }


def _order_row(item, tail):
    """목록 한 줄."""
    order, ctx, lat, lng = item['order'], item['ctx'], item['lat'], item['lng']
    return {
        'id': order.id,
        'customer_name': ctx['customer_name'],
        'phone': ctx['phone'],
        'address': ctx['address_to_use'],
        'product': ctx['product'],
        'status': order.status,
        'received_date': _format_date(order.received_date),
        'measurement_date': _format_date(ctx['measurement_date']),
        'measurement_time': ctx.get('measurement_time'),
        'scheduled_date': _format_date(ctx['scheduled_date']),
        'completion_date': _format_date(order.completion_date),
        'manager_name': ctx['manager_name'],
        'notes': order.notes or '-',
        'conversion_status': item['conversion_status'],
        'latitude': float(lat) if lat is not None else None,
        'longitude': float(lng) if lng is not None else None,
        **tail,
    }


def _marker_row(item, tail):
    """핀 하나."""
    order, ctx = item['order'], item['ctx']
    return {
        'id': order.id,
        'customer_name': ctx['customer_name'],
        'latitude': float(item['lat']),
        'longitude': float(item['lng']),
        'address': ctx['address_to_use'],
        'product': ctx['product'],
        'status': order.status,
        'received_date': _format_date(order.received_date),
        'measurement_time': ctx.get('measurement_time'),
        'phone': ctx['phone'],
        'manager_name': ctx['manager_name'],
        **tail,
    }


def build_measurement_snapshot(orders, manager_filter=None, measurement_manager_options=None,
                               use_manager_colors=True):
    """주문으로 지도 한 벌(목록 · 핀 · 건수)을 만든다.

    Args:
        orders: 자가 실측을 모두 마친 주문을 뺀 목록
        manager_filter: 담당자(일부만 맞아도 된다)
        measurement_manager_options: 실측 담당 목록. 없으면 설정에서 읽는다
        use_manager_colors: False 면 담당 색을 주지 않는다. AS 지도는 핀을 상태 색으로 칠한다
    """
    prepared = [item for item in map(_prepare_order, orders) if _manager_matches(item, manager_filter)]
    colors = _manager_colors(prepared, measurement_manager_options) if use_manager_colors else {}
    orders_list = []
    markers = []
    for item in prepared:
        tail = _color_and_visit_cells(item, colors)
        orders_list.append(_order_row(item, tail))
        if item['lat'] is not None and item['lng'] is not None:
            markers.append(_marker_row(item, tail))

    # 겹친 자리라는 표시만 붙인다. 핀을 묶고 벌리는 일은 화면이 한다.
    _annotate_marker_metadata(orders_list, markers)
    statuses = Counter(item['conversion_status'] for item in prepared)
    return {
        'orders': orders_list,
        'markers': markers,
        'summary': {
            'total_orders': len(orders_list),
            'marker_count': len(markers),
            'pending_count': statuses['pending'],
            'failed_count': statuses['failed'],
            'success_count': statuses['success'],
        },
    }
