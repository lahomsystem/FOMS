"""따로 정한 화면이 없는 지도(날짜 · 상태로 고른 주문)의 자료를 만든다."""

from foms.areas.site_map.queries.map_orders import _query_map_orders
from foms.areas.site_map.service.geocode_queue import _resolve_pending_geocodes
from foms.areas.site_map.service.payload import _build_map_payload


def load_general_payload(db, req, *, enqueue, log):
    """주문을 찾아 지도 자료를 만든다. enqueue 면 좌표 없는 주문의 좌표 찾기도 맡긴다."""
    def build(enqueue_missing):
        orders = _query_map_orders(
            db,
            date_filter=req.date,
            status_filter=req.status,
            dashboard=req.dashboard,
            limit=req.scan_limit,
        )
        return _build_map_payload(
            orders,
            manager_filter=req.manager,
            search_query=req.search,
            enqueue_missing=enqueue_missing,
            result_limit=req.limit,
        )

    payload = build(enqueue)
    if not enqueue:
        return payload
    return _resolve_pending_geocodes(db, payload, lambda: build(False), log=log)
