"""출고 지도(``/map_view?dashboard=shipment``, 2026-12-08) — 실측 지도와 같은 카카오 지도에 그날 출고 집을 찍는다.

출고 표가 지도 단추 주소에 ``o=<주문>-<번호>[a],...`` 로 표 번호를 실어 보낸다(``a`` = AS 줄). 지도는 그 주문만 그 번호로 찍고,
AS 줄은 빨간 핀으로 따로 보인다. 번호가 없는 주소(바로 연 지도)는 그날 시공 · AS 방문 일정이 있는 주문을 찍는다.
핀 색은 지도 스크립트가 이미 읽는 ``manager_bg_color`` · ``manager_bg_source='palette'`` 로 준다(지도 스크립트 무변경).
"""
from __future__ import annotations

from typing import Any

from flask import jsonify
from sqlalchemy import or_

from db import get_db
from models import Order, OrderScheduleDate
from foms.services.datetime_kst import now_utc_naive
from foms.services.jobs.queue import enqueue_geocode_order_address
from foms.services.shipment_dashboard_helpers import (
    AS_SHIPMENT_STATUSES,
    shipment_as_visit_condition,
    shipment_dashboard_order_scope,
)

#: 한 번에 찍는 주문 수 상한(출고 표 300줄과 같은 크기).
SHIP_MAP_MAX = 300
#: AS 핀 · 일반 핀 색(출고 시안 — AS 빨강 · 출고 파랑).
AS_PIN = ("#B42318", "#FFFFFF")
SHIP_PIN = ("#2563EB", "#FFFFFF")


def parse_ship_marks(raw: str | None) -> dict[int, tuple[int, bool]]:
    """``"12-1,40-2a"`` → ``{12: (1, False), 40: (2, True)}``. 틀린 조각은 버린다."""
    marks: dict[int, tuple[int, bool]] = {}
    for part in str(raw or "").split(",")[:SHIP_MAP_MAX]:
        part = part.strip()
        is_as = part.endswith("a")
        oid, _, no = part.rstrip("a").partition("-")
        if oid.isdigit() and no.isdigit():
            marks[int(oid)] = (int(no), is_as)
    return marks


def _construction_time(order: Any) -> str:
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    return str(shipment.get("construction_time") or construction.get("time") or "").strip()


def _query_day_orders(db: Any, date_filter: str | None, marks: dict[int, tuple[int, bool]]) -> list:
    query = db.query(Order).filter(Order.active_filter())
    if marks:
        return query.filter(Order.id.in_(list(marks))).all()
    if not date_filter:
        return []
    return (
        query.filter(shipment_dashboard_order_scope())
        .join(OrderScheduleDate, Order.id == OrderScheduleDate.order_id)
        .filter(OrderScheduleDate.date == date_filter)
        .filter(or_(
            shipment_as_visit_condition(OrderScheduleDate.kind),
            OrderScheduleDate.kind == "construction",
        ))
        .distinct(Order.id).order_by(Order.id.desc()).limit(SHIP_MAP_MAX).all()
    )


def decorate_ship_items(items: list[dict], orders_by_id: dict[int, Any], marks: dict[int, tuple[int, bool]]) -> None:
    """지도 점 · 목록 칸에 표 번호 · AS 표시 · 시공 시간 · 핀 색을 붙인다(제자리)."""
    for item in items:
        order = orders_by_id.get(item.get("id"))
        no, is_as = marks.get(item.get("id"), (0, False))
        if not marks and order is not None:
            is_as = str(getattr(order, "status", "") or "") in AS_SHIPMENT_STATUSES
        name = str(item.get("customer_name") or "-")
        label = (f"AS {no}" if is_as else str(no)) if no else ("AS" if is_as else "")
        item["customer_name"] = f"{label} {name}".strip()
        item["pin_prefix"], item["pin_name"] = label, name  # 지도 핀은 이름만 8글자로 센다(번호에 밀려 잘리지 않게)
        item["ship_no"] = no
        item["ship_as"] = is_as
        if order is not None:
            item["measurement_time"] = _construction_time(order)
        bg, text = AS_PIN if is_as else SHIP_PIN
        item["manager_bg_color"], item["manager_text_color"], item["manager_bg_source"] = bg, text, "palette"


def shipment_map_data_response(build_payload: Any, *, date_filter: str | None, marks_raw: str | None,
                               manager_filter: str, search_query: str, enqueue: bool, limit: int):
    """``/api/map_data?dashboard=shipment`` 응답 — 지도 점은 번호 차례로 정렬한다.

    ``build_payload`` = ``erp_map._build_map_payload``(부르는 쪽이 넘긴다 — 두 모듈이 서로 import 하지 않게).
    """
    db = get_db()
    marks = parse_ship_marks(marks_raw)
    orders = _query_day_orders(db, date_filter, marks)
    if marks:
        orders.sort(key=lambda o: marks.get(o.id, (9999, False))[0])
    payload = build_payload(orders, manager_filter=manager_filter, search_query=search_query,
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


def _queue_geocodes(db: Any, payload: dict) -> dict:
    """좌표 없는 집을 지오코딩 큐에 넣는다(큐가 안 되면 넘어간다 — 다음 새로 고침 때 다시 넣는다)."""
    queued = False
    for order in payload.get("to_geocode") or []:
        if enqueue_geocode_order_address(order.id):
            order.geocode_status = "pending"
            order.geocoded_at = now_utc_naive()
            queued = True
    if queued:
        db.commit()
    return payload
