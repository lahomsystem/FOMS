"""기사님 폰 — 줄마다 고객 이름, 주문마다 그날 시공한 도면을 붙인다.

도면은 폰 시공 탭과 같은 규칙으로 고른다. 확정 도면에서 다른 사람 품목 · 다른 날 품목의 장을 빼고, AS 방문이면 AS 도면을
앞에 둔다. 주소 · 전화는 붙이지 않는다. 쿼리는 주문 한 번, 도면 한 번, AS 가 있는 달만 AS 도면 한 번이다.
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Mapping

from foms.services.construction.as_visit_drawings import as_drawing_items, office_as_drawings
from foms.services.construction.my_drawings import other_people_drawing_views
from foms.services.construction_dashboard_display import enrich_construction_mobile_rows
from foms.services.installer_pay.phone_view_lines import KIND_AS, KIND_ITEM, KIND_MANUAL, KIND_REMAKE
from models import Order

_WORK_KINDS = (KIND_ITEM, KIND_AS, KIND_REMAKE, KIND_MANUAL)


def _orders(db: Any, ids: list[int]) -> dict[int, Order]:
    return {int(o.id): o for o in db.query(Order).filter(Order.id.in_(ids)).all()} if ids else {}


def _final_drawings(db: Any, orders: Mapping[int, Any]) -> dict[int, list[dict[str, Any]]]:
    """주문 번호별 확정 도면 ``[{url, thumb, title, is_pdf}]``. 시공 탭이 고르는 그림을 그대로 쓴다."""
    rows: list[dict[str, Any]] = [{"id": oid, "structured_data": o.structured_data} for oid, o in orders.items()]
    enrich_construction_mobile_rows(rows, db, mobile_v2_active=True, drawing_only=True)
    return {row["id"]: [{"url": x["view"], "thumb": x["thumb"], "title": x["label"], "is_pdf": False}
                        for x in row["attachment_preview_items"]] for row in rows}


def _drawings_of_day(order: Any, worker: Any, day: str, finals: list[dict[str, Any]],
                     as_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    hidden = other_people_drawing_views(order, worker, day)
    return as_items + [x for x in finals if x["url"] not in hidden]


def attach_orders(db: Any, days: list[dict[str, Any]], worker_name: Any) -> None:
    """날짜별 칸의 줄에 ``customer`` 를, 주문마다 그날 마지막 시공 줄에 ``drawings`` 를 넣는다(받은 칸을 고친다)."""
    lines = [(d["key"], ln) for d in days for ln in d["lines"] if ln["ref"]["order_id"] is not None]
    orders = _orders(db, sorted({int(ln["ref"]["order_id"]) for _day, ln in lines}))
    if not orders:
        return
    worker = SimpleNamespace(name=worker_name, username=None)
    finals = _final_drawings(db, orders)
    as_visits = {(day, ln["ref"]["order_id"]) for day, ln in lines if ln["kind"] == KIND_AS}
    office = office_as_drawings(db, (oid for _day, oid in as_visits))
    last: dict[tuple[str, Any], dict[str, Any]] = {}
    for day, ln in lines:
        order = orders.get(int(ln["ref"]["order_id"]))
        if order is None:
            continue
        ln["customer"] = str(order.customer_name or "").strip()
        if ln["kind"] in _WORK_KINDS:
            last[(day, ln["ref"]["order_id"])] = ln
    for (day, oid), ln in last.items():
        order = orders[int(oid)]
        as_items = as_drawing_items(order.structured_data, office.get(int(oid))) if (day, oid) in as_visits else []
        ln["drawings"] = _drawings_of_day(order, worker, day, finals.get(int(oid), []), as_items)
