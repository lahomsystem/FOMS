"""지도가 부르는 주소(핀 자료 · 길 찾기)."""

from __future__ import annotations

from flask import current_app, g, jsonify, request

from foms.areas.site_map.routes.as_map import as_map_data_response
from foms.areas.site_map.routes.ship_map import shipment_map_data_response
from foms.areas.site_map.schemas.map_filters import read_map_request
from foms.areas.site_map.service.general_map import load_general_payload
from foms.areas.site_map.service.measure_map import load_measurement_snapshot
from foms.core.address import ROUTE_FAILURE_NO_ROUTE, FOMSAddressConverter
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception

_ROUTE_FAILED = "경로를 계산하지 못했습니다. 잠시 뒤 다시 해 주세요."


@login_required
def api_map_data():
    """지도에 찍을 주문을 돌려준다. enqueue=1 이면 좌표 없는 주문의 좌표 찾기도 맡긴다."""
    try:
        req = read_map_request(request.args)
        enqueue = (request.args.get('enqueue') or '').strip() == '1'
        if req.dashboard == 'as':
            return as_map_data_response(
                search_query=req.search,
                manager_filter=req.manager,
                bucket=req.bucket,
                limit=req.limit,
                enqueue=enqueue,
                avail_days=req.avail_days,
                avail_time=req.avail_time,
            )
        if req.dashboard == 'shipment':
            return shipment_map_data_response(
                date_filter=req.date,
                marks_raw=request.args.get('o'),
                manager_filter=req.manager,
                search_query=req.search,
                enqueue=enqueue,
                limit=req.limit,
            )
        if req.dashboard == 'measurement' and req.date:
            return _measurement_map_data(req, enqueue)
        return _general_map_data(req, enqueue)
    except Exception:  # noqa: BLE001 — 지도는 어떤 잘못이든 이 모양의 답을 받아 안내 글을 띄운다
        log_handled_exception("map-data")
        return jsonify({
            'success': False,
            'error': '지도에 보여 줄 주문을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'
        }), 500


def _measurement_map_data(req, enqueue):
    """하루치 실측 지도의 답."""
    snapshot = load_measurement_snapshot(
        get_db(), req, current_user=getattr(g, 'current_user', None), enqueue=enqueue
    )
    return jsonify({
        'success': True,
        'orders': snapshot['orders'],
        'markers': snapshot['markers'],
        'summary': snapshot['summary'],
        'data': snapshot['markers'],
    })


def _general_map_data(req, enqueue):
    """나머지 지도의 답."""
    payload = load_general_payload(get_db(), req, enqueue=enqueue, log=current_app.logger)
    return jsonify({
        'success': True,
        'data': payload['map_data'],
        'orders': payload['orders'],
        'total_orders': len(payload['orders']),
        'converted_orders': len(payload['map_data']),
        'skipped_no_coords': payload['skipped_no_coords'],
    })


@login_required
def api_calculate_route():
    """두 지점 간 경로 계산 API"""
    try:
        start_lat = request.args.get('start_lat', type=float)
        start_lng = request.args.get('start_lng', type=float)
        end_lat = request.args.get('end_lat', type=float)
        end_lng = request.args.get('end_lng', type=float)
        if not all([start_lat, start_lng, end_lat, end_lng]):
            return jsonify({'success': False, 'error': '출발지와 도착지 좌표가 모두 필요합니다.'}), 400
        converter = FOMSAddressConverter()
        route_result = converter.calculate_route(start_lat, start_lng, end_lat, end_lng)
        if route_result['status'] == 'success':
            return jsonify({'success': True, 'data': route_result})
        current_app.logger.warning("[calculate_route] %s", route_result['message'])
        no_route = route_result.get('failure_kind') == ROUTE_FAILURE_NO_ROUTE
        return jsonify({'success': False, 'error': '경로를 찾을 수 없습니다.' if no_route else _ROUTE_FAILED}), 400
    except Exception:  # noqa: BLE001 — 바깥 길 찾기가 어떻게 실패하든 기록하고 정한 글로 답한다
        log_handled_exception("calculate-route")
        return jsonify({'success': False, 'error': _ROUTE_FAILED}), 500


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_map.api_map_data": api_map_data, "erp_map.api_calculate_route": api_calculate_route}
