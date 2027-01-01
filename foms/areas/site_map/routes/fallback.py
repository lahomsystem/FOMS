"""서버가 만든 지도 쪽을 내주는 주소. 화면이 카카오 지도를 띄우지 못할 때 쓴다."""

from __future__ import annotations

from flask import current_app, g, jsonify, request

from foms.areas.site_map.routes.as_map import AS_MAP_DEFAULT_TITLE, as_generate_map_response
from foms.areas.site_map.routes.map_page_reply import NO_MAP_HTML, no_pin_message, snapshot_page_reply
from foms.areas.site_map.schemas.map_filters import read_map_request
from foms.areas.site_map.service.general_map import load_general_payload
from foms.areas.site_map.service.map_page import FOMSMapGenerator
from foms.areas.site_map.service.measure_map import load_measurement_snapshot
from foms.core.auth import login_required
from foms.core.db import get_db


@login_required
def api_generate_map():
    """지도 한 장을 HTML 로 만들어 돌려준다."""
    try:
        req = read_map_request(request.args)
        title = request.args.get('title', '주문 위치 지도')
        if req.dashboard == 'as':
            return as_generate_map_response(
                search_query=req.search,
                manager_filter=req.manager,
                bucket=req.bucket,
                limit=req.limit,
                title=request.args.get('title') or AS_MAP_DEFAULT_TITLE,
                avail_days=req.avail_days,
                avail_time=req.avail_time,
            )
        if req.dashboard == 'measurement' and req.date:
            snapshot = load_measurement_snapshot(
                get_db(), req, current_user=getattr(g, 'current_user', None), enqueue=True
            )
            return snapshot_page_reply(
                snapshot, title, no_orders_message=f'{title}에 해당하는 주문이 없습니다.'
            )
        return _general_page(req, title)
    except Exception as e:  # noqa: BLE001 — 지도는 어떤 잘못이든 이 모양의 답을 받아 안내 글을 띄운다
        current_app.logger.error("generate_map error: %s", e, exc_info=True)
        return jsonify({'success': False, 'error': '지도를 만들지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


def _general_page(req, title):
    """날짜 · 상태로 고른 주문의 지도 쪽."""
    payload = load_general_payload(get_db(), req, enqueue=True, log=current_app.logger)
    map_generator = FOMSMapGenerator()
    pins, orders = payload['map_data'], payload['orders']
    reply = {
        'success': True,
        'total_orders': len(orders),
        'converted_orders': len(pins),
        'skipped_no_coords': payload['skipped_no_coords'],
        'orders': orders,
    }
    if pins:
        page = map_generator.create_map(pins, title)
        return jsonify({**reply, 'map_html': page._repr_html_() if page else NO_MAP_HTML})
    page = map_generator.create_empty_map(title)
    if not page:
        return jsonify({'success': False, 'error': '지도를 생성할 수 없습니다.'})
    return jsonify({
        **reply,
        'map_html': page._repr_html_(),
        'message': no_pin_message(title, orders, f'{title}에 해당하는 주문이 없습니다.'),
    })


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_map.api_generate_map": api_generate_map}
