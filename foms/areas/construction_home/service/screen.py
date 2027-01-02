"""시공 화면 한 장에 보일 값을 차례대로 모은다."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from sqlalchemy.orm import Query

from foms.areas.construction_home.queries.list_scope import visible_orders
from foms.areas.construction_home.schemas.page import PageAsk, PageShape
from foms.areas.construction_home.service.counts import count_shown_rows, read_attachment_counts, read_summary
from foms.areas.construction_home.service.device_page import build_phone, build_tablet, list_site_drawings
from foms.areas.construction_home.service.list_page import build_rows, read_list
from foms.areas.construction_home.service.rows import build_construction_process_steps, enrich_construction_mobile_rows
from foms.services.common.ept_b7_profile import phase
from foms.services.construction.split_lists import attach_list_split
from foms.services.orders.item_construction_view import split_production_candidate_ids


def _split_ids(query: Query, ask: PageAsk, shape: PageShape) -> list[int]:
    """숫자판과 목록에 더할, 생산 중인데 먼저 나눠 시공하는 주문 번호.

    태블릿 가로 화면과 휴대폰 화면은 그런 집을 스스로 싣고, 한 집 보기는 목록을 읽지 않으므로 묻지 않는다.
    """
    if shape.tablet or shape.phone or ask.filters.focus_order_id:
        return []
    return split_production_candidate_ids(query)


def build_screen(db: Any, ask: PageAsk, shape: PageShape) -> dict[str, Any]:
    """템플릿에 넘길 이름과 값."""
    query = visible_orders(db, ask)
    split_ids = _split_ids(query, ask, shape)
    summary = read_summary(query, ask, split_ids)
    listed = read_list(db, query, ask, shape, split_ids)
    tablet = build_tablet(db, ask, shape.tablet, listed.orders)
    detail = tablet.get("detail")
    if detail:
        listed = replace(listed, orders=detail["orders"], total_orders=len(detail["orders"]))
    phone = build_phone(db, ask, shape.phone, listed.orders)
    attachments = read_attachment_counts(db, listed.orders)
    rows = build_rows(ask, shape, listed, attachments, split_ids=split_ids, visit_day=(detail or {}).get("date") or None)
    narrowed = ask.filters.q or ask.filters.focus_order_id
    steps = build_construction_process_steps(count_shown_rows(rows) if narrowed else summary["step_stats"])
    with phase("mobile_enrich"):
        enrich_construction_mobile_rows(rows, db, mobile_v2_active=shape.mobile_v2, drawing_only=True)
    if not shape.phone:
        attach_list_split(rows, listed.orders)
    if phone.get("site"):
        phone["site_drawings"] = list_site_drawings(phone, rows, listed.orders[0])
    return {
        "orders": rows,
        "kpis": summary["kpis"],
        "process_steps": steps,
        "page": listed.page,
        "per_page": listed.per_page,
        "total_pages": listed.total_pages,
        "total_orders": listed.total_orders,
        "cons_tablet": tablet,
        "cons_phone": phone,
        "site": phone.get("site"),
        "site_drawings": phone.get("site_drawings") or [],
    }
