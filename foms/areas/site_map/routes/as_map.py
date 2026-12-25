"""AS 지도의 답을 만든다."""

from __future__ import annotations

from flask import jsonify

from foms.areas.site_map.routes.map_page_reply import snapshot_page_reply
from foms.areas.site_map.service.as_snapshot import _build_as_map_snapshot
from foms.core.db import get_db

AS_MAP_DEFAULT_TITLE = 'AS 미완료 지도'


def as_map_data_response(*, search_query: str, manager_filter: str,
                         bucket: str, limit: int, enqueue: bool = False,
                         avail_days: str = '', avail_time: str = ''):
    """JSON response for `/api/map_data` when `dashboard=as`.

    ``enqueue``면 좌표 없는 주문의 지오코딩을 트리거한다(카카오 클라 렌더 최초 로드용).
    """
    db = get_db()
    snapshot, truncated, unknown_excluded = _build_as_map_snapshot(
        db, search_query=search_query, manager_filter=manager_filter,
        bucket=bucket, limit=limit, enqueue=enqueue,
        avail_days=avail_days, avail_time=avail_time,
    )
    summary = dict(snapshot['summary'])
    summary['limit_truncated'] = truncated  # 묵시 잘림 금지 — 클라 배너 노출용
    summary['availability_unknown_excluded'] = unknown_excluded
    return jsonify({
        'success': True,
        'orders': snapshot['orders'],
        'markers': snapshot['markers'],
        'summary': summary,
        'data': snapshot['markers'],
    })


def as_generate_map_response(*, search_query: str, manager_filter: str,
                             bucket: str, limit: int, title: str,
                             avail_days: str = '', avail_time: str = ''):
    """JSON response for `/api/generate_map` when `dashboard=as` (folium 폴백)."""
    db = get_db()
    snapshot, truncated, _unknown = _build_as_map_snapshot(
        db, search_query=search_query, manager_filter=manager_filter,
        bucket=bucket, limit=limit, enqueue=True,
        avail_days=avail_days, avail_time=avail_time,
    )
    return snapshot_page_reply(
        snapshot,
        title,
        no_orders_message='AS 미완료 주문이 없습니다.',
        extra={'limit_truncated': truncated},
    )
