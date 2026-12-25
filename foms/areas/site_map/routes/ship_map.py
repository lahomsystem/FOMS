"""출고 지도의 답을 만든다."""

from __future__ import annotations

from flask import jsonify

from foms.areas.site_map.queries.ship_orders import _query_day_orders
from foms.areas.site_map.schemas.ship_marks import parse_ship_marks
from foms.areas.site_map.service.geocode_queue import _queue_geocodes
from foms.areas.site_map.service.payload import _build_map_payload
from foms.areas.site_map.service.ship_pins import decorate_ship_items
from foms.core.db import get_db


def shipment_map_data_response(*, date_filter: str | None, marks_raw: str | None,
                               manager_filter: str, search_query: str, enqueue: bool, limit: int):
    """출고 지도의 답. 표 번호를 받았으면 그 번호 차례로 늘어놓는다."""
    db = get_db()
    marks = parse_ship_marks(marks_raw)
    orders = _query_day_orders(db, date_filter, marks)
    if marks:
        orders.sort(key=lambda o: marks.get(o.id, (9999, False))[0])
    payload = _build_map_payload(orders, manager_filter=manager_filter, search_query=search_query,
                                 enqueue_missing=enqueue, result_limit=limit)
    if enqueue and payload.get("to_geocode"):
        # 일반 지도의 동기 폴백은 실측 · 일반 쿼리로 다시 읽어 출고 집이 바뀐다 — 큐에 넣기만 하고 지금 목록을 그대로 쓴다.
        _queue_geocodes(db, payload)
    by_id = {o.id: o for o in orders}
    decorate_ship_items(payload["map_data"], by_id, marks)
    decorate_ship_items(payload["orders"], by_id, marks)
    return jsonify({
        "success": True,
        "data": payload["map_data"],
        "orders": payload["orders"],
        "total_orders": len(payload["orders"]),
        "converted_orders": len(payload["map_data"]),
        "skipped_no_coords": payload.get("skipped_no_coords", 0),
    })
