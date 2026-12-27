"""지도 핀과 목록에 보일 주문 값을 고른다. 표 칸보다 접수 화면에서 적은 값이 먼저다."""

from foms.services.erp_display import normalize_manager_name


def read_order_fields(order, read_address):
    """주문에서 이름 · 전화 · 주소 · 제품 · 날짜 · 담당을 고른다.

    Args:
        order: 주문
        read_address: 접수 화면의 현장 칸을 받아 주소를 돌려주는 함수. None 이면 표 칸의 주소를 쓴다.
            실측 · AS 지도와 나머지 지도가 주소를 다듬는 법이 달라서 밖에서 받는다.
    """
    fields = {
        'customer_name': order.customer_name,
        'phone': order.phone,
        'address': order.address,
        'product': order.product,
        'measurement_date': order.measurement_date,
        'measurement_time': order.measurement_time,
        'scheduled_date': order.scheduled_date,
        'manager_name': order.manager_name or '-',
    }
    if not (order.is_erp_order and order.structured_data):
        return fields

    sd = order.structured_data
    customer = (sd.get('parties') or {}).get('customer') or {}
    _put(fields, 'customer_name', customer.get('name'))
    _put(fields, 'phone', customer.get('phone'))
    address = read_address(sd.get('site') or {})
    if address is not None:
        fields['address'] = address
    _put(fields, 'product', _product_label(sd.get('items') or []))
    schedule = sd.get('schedule') or {}
    measurement = schedule.get('measurement') or {}
    _put(fields, 'measurement_date', measurement.get('date'))
    _put(fields, 'measurement_time', measurement.get('time'))
    _put(fields, 'scheduled_date', (schedule.get('construction') or {}).get('date'))
    _put(fields, 'manager_name', normalize_manager_name(
        (sd.get('parties') or {}).get('manager'),
        fields['manager_name'],
    ))
    return fields


def _put(fields, key, value):
    """적힌 값이 있을 때만 바꾼다."""
    if value:
        fields[key] = value


def _product_label(items):
    """첫 제품 이름. 둘 이상이면 '외 몇 개'를 붙인다."""
    if not items:
        return None
    name = items[0].get('product_name') or items[0].get('name')
    if name and len(items) > 1:
        return f"{name} 외 {len(items) - 1}개"
    return name


def order_coords(order):
    """(위도, 경도). 하나라도 없으면 None."""
    lat = getattr(order, 'lat', None)
    lng = getattr(order, 'lng', None)
    return None if lat is None or lng is None else (lat, lng)
