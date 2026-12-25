"""지도가 부르는 주소(핀 자료 · 길 찾기)."""

from __future__ import annotations

from flask import current_app, g, jsonify, request

from foms.api.erp_map import _get_address_converter
from foms.areas.site_map.routes.as_map import as_map_data_response
from foms.areas.site_map.routes.ship_map import shipment_map_data_response
from foms.areas.site_map.schemas.map_filters import read_map_request
from foms.areas.site_map.service.general_map import load_general_payload
from foms.areas.site_map.service.measure_map import load_measurement_snapshot
from foms.core.auth import login_required
from foms.core.db import get_db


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
    except Exception as e:  # noqa: BLE001 — 지도는 어떤 잘못이든 이 모양의 답을 받아 안내 글을 띄운다
        current_app.logger.exception("지도 자료를 만들지 못했다")
        return jsonify({
            'success': False,
            'error': str(e)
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
        converter = _get_address_converter()
        route_result = converter.calculate_route(start_lat, start_lng, end_lat, end_lng)
        if route_result['status'] == 'success':
            return jsonify({'success': True, 'data': route_result})
        return jsonify({'success': False, 'error': route_result['message']}), 400
    except Exception as e:  # noqa: BLE001 — 바깥 길 찾기가 어떻게 실패하든 까닭을 글로 돌려준다
        current_app.logger.exception("길 찾기를 하지 못했다")
        return jsonify({'success': False, 'error': f'경로 계산 중 오류: {str(e)}'}), 500


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_map.api_map_data": api_map_data, "erp_map.api_calculate_route": api_calculate_route}
