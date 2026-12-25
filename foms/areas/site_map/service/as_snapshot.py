"""AS 지도 한 벌을 만든다."""

from __future__ import annotations

from foms.areas.site_map.queries.as_orders import build_as_incomplete_map_query
from foms.areas.site_map.service.as_pins import apply_as_map_display_fields
from foms.areas.site_map.service.geocode_queue import _enqueue_missing_measurement_geocodes
from foms.areas.site_map.service.snapshot import build_measurement_snapshot


def _build_as_map_snapshot(db, *, search_query: str, manager_filter: str,
                           bucket: str, limit: int, enqueue: bool,
                           avail_days: str = '', avail_time: str = ''):
    """AS 미완료 주문 조회 + 지오코딩 트리거 + snapshot 조립 (공용 내부 헬퍼).

    Returns:
        (snapshot, truncated, unknown_excluded): canonical DTO, limit 잘림 여부,
        가능시간 필터로 제외된 미기입 건수(필터 미사용 시 0 — 묵시 누락 금지 고지용).
    """
    query = build_as_incomplete_map_query(
        db, search_query, manager_filter, bucket=bucket,
        avail_days=avail_days, avail_time=avail_time, limit=limit
    )
    orders = query.all()
    if enqueue:
        _enqueue_missing_measurement_geocodes(db, orders)
    # AS 모집단은 실측 담당자 설정과 무관 — 마커는 상태색(use_manager_colors=False)
    snapshot = build_measurement_snapshot(
        orders, manager_filter, use_manager_colors=False
    )
    # v3: AS 정보 표면(버킷·방문일 D-day·내용 요약·유무상·접수일) 보강 — as 모드 전용.
    apply_as_map_display_fields(snapshot, orders, db)
    truncated = len(orders) >= limit

    # '가능' 필터가 켜졌을 때 미기입(availability 부재) 건수 — 초기엔 전건 미기입이라
    # 필터 결과가 비면 "없다"가 아니라 "아직 안 적었다"임을 화면에 고지해야 한다.
    unknown_excluded = 0
    filtering = (avail_days or '').strip().lower() in ('weekday', 'weekend') or \
        (avail_time or '').strip().lower() in ('am', 'pm', 'evening')
    if filtering:
        unknown_excluded = build_as_incomplete_map_query(
            db, search_query, manager_filter, bucket=bucket,
            avail_days='unknown', limit=limit
        ).count()
    return snapshot, truncated, unknown_excluded
