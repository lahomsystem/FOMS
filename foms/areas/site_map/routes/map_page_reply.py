"""서버가 만든 지도 한 장을 답에 담는다. 실측 지도와 AS 지도가 함께 쓴다."""

from flask import jsonify

from foms.areas.site_map.service.map_page import FOMSMapGenerator

NO_MAP_HTML = '<div class="error-message">지도를 생성할 수 없습니다.</div>'


def no_pin_message(title, orders, no_orders_message):
    """핀이 하나도 없을 때의 안내 글. 주문은 있는데 좌표가 없는 것과, 주문이 아예 없는 것을 나눈다."""
    if orders:
        return f'{title} 지도에 표시할 마커가 없습니다. 우측 목록에서 주소 오류를 확인하세요.'
    return no_orders_message


def snapshot_page_reply(snapshot, title, *, no_orders_message, extra=None):
    """지도 한 벌(snapshot)로 지도 쪽을 만들어 답한다. extra 는 답에 더할 값이다."""
    map_generator = FOMSMapGenerator()
    orders = snapshot['orders']
    reply = {
        'success': True,
        'total_orders': len(orders),
        'orders': orders,
        'snapshot': snapshot,
        **(extra or {}),
    }
    if snapshot['markers']:
        page = map_generator.create_map(snapshot['markers'], title)
        return jsonify({**reply, 'map_html': page._repr_html_() if page else NO_MAP_HTML})
    page = map_generator.create_empty_map(title)
    return jsonify({
        **reply,
        'map_html': page._repr_html_() if page else '',
        'message': no_pin_message(title, orders, no_orders_message),
    })
