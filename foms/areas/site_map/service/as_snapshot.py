"""AS 지도 한 벌을 만든다."""

from __future__ import annotations

from foms.areas.site_map.queries.as_orders import build_as_incomplete_map_query
from foms.areas.site_map.service.as_pins import apply_as_map_display_fields
from foms.areas.site_map.service.geocode_queue import _enqueue_missing_measurement_geocodes
from foms.areas.site_map.service.snapshot import build_measurement_snapshot


def _build_as_map_snapshot(db, *, search_query: str, manager_filter: str,
                           bucket: str, limit: int, enqueue: bool,
                           avail_days: str = '', avail_time: str = ''):
    """끝나지 않은 AS 주문을 읽어 지도 자료를 만든다. 좌표가 없는 주문은 좌표 찾기도 맡긴다.

    Returns:
        (snapshot, truncated, unknown_excluded): 지도 자료, 상한에 걸려 잘렸는지,
        가능 시간을 적지 않아 필터에서 빠진 건수(필터를 쓰지 않으면 0).
    """
    query = build_as_incomplete_map_query(
        db, search_query, manager_filter, bucket=bucket,
        avail_days=avail_days, avail_time=avail_time, limit=limit
    )
    orders = query.all()
    if enqueue:
        _enqueue_missing_measurement_geocodes(db, orders)
    # AS 주문은 실측 담당자와 상관이 없어 핀을 담당자 색이 아니라 상태 색으로 칠한다.
    snapshot = build_measurement_snapshot(
        orders, manager_filter, use_manager_colors=False
    )
    # AS 지도에만 보이는 값(구분 · 방문일까지 남은 날 · 내용 요약 · 유상/무상 · 접수일)을 더한다.
    apply_as_map_display_fields(snapshot, orders, db)
    truncated = len(orders) >= limit

    # 가능 시간으로 거를 때, 가능 시간을 적지 않아 빠진 주문을 센다. 결과가 비었을 때
    # 맞는 주문이 없는 것인지 아직 적지 않은 것인지 화면에서 알려 주려는 것이다.
    unknown_excluded = 0
    filtering = (avail_days or '').strip().lower() in ('weekday', 'weekend') or \
        (avail_time or '').strip().lower() in ('am', 'pm', 'evening')
    if filtering:
        unknown_excluded = build_as_incomplete_map_query(
            db, search_query, manager_filter, bucket=bucket,
            avail_days='unknown', limit=limit
        ).count()
    return snapshot, truncated, unknown_excluded
