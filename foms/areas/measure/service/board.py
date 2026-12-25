"""실측 현황의 날짜 칸 · 표 · 품목 묶음을 잠깐 담아 두고 꺼내 쓴다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from foms.areas.measure.queries.board import list_days, on_chosen_days, recent_orders
from foms.areas.measure.schemas.look import Look
from foms.areas.measure.service.main_rows import compute_measurement_main_rows_blob, hydrate_measurement_main_rows
from foms.areas.measure.service.panel import compute_measurement_panel_assembly, compute_measurement_product_items_build
from foms.core.cache import build_dashboard_cache_key, get_or_compute_dashboard_slice
from foms.services.auth.freelancer_lists import list_user_visibility_fingerprint
from foms.services.common.dashboard_cache import TTL_PANEL_ROWS, TTL_PAYLOAD_ASSEMBLY
from foms.services.common.ept_b7_profile import phase


def date_cards(db, look: Look) -> list[dict]:
    """오늘부터 두 주 동안의 날짜 칸."""
    filters = look.filters
    # 고른 날짜는 이름에 넣지 않는다. 넣으면 날짜를 누를 때마다 칸 전체를 다시 센다.
    fingerprint = {
        **_who(look, version=4),
        "filters": {
            "q": filters.search_q,
            "mine": "1" if look.mine else "",
            "range_start": filters.range_start_str,
            "range_end": filters.range_end_str,
            "panel_anchor": look.today_date,
        },
    }
    with phase("panel"):
        blob = _cached("measurement_panel_assembly", TTL_PANEL_ROWS, fingerprint, lambda: compute_measurement_panel_assembly(
            recent_orders(db, look), look.user, look.mine, '',
            filters.range_start, filters.range_end, filters.range_start_str, filters.range_end_str,
        ))
    # 담아 둔 값은 여러 요청이 나눠 쓴다. 고쳐 쓰지 말고 새 dict 로 고른 표시를 입힌다.
    return [{**card, "is_selected": card.get("date") == filters.selected_date} for card in blob["panel_summary_stat_cards"]]


def list_rows(db, look: Look) -> tuple[list, list[int], int]:
    """표의 줄, 일정표에 없어 따로 찾아 더한 주문 번호, 상한으로 자르기 전의 건수."""
    filters = look.filters
    base = recent_orders(db, look, list_days(look))
    fingerprint = {**_who(look, version=3), "filters": _list_filters(look), "focus_order": look.focus_order_id}
    with phase("main_rows"):
        blob = _cached("main_rows", TTL_PANEL_ROWS, fingerprint, lambda: compute_measurement_main_rows_blob(
            db, base, on_chosen_days(base, look), look.user, look.mine,
            filters.selected_date, filters.use_range, filters.use_single_day, filters.date_from, filters.date_to,
            look.focus_order_id, look.partner_org,
        ))
    with phase("hydrate"):
        rows, added_ids = hydrate_measurement_main_rows(
            base, blob,
            selected_date=filters.selected_date, use_range=filters.use_range, use_single_day=filters.use_single_day,
            date_from=filters.date_from, date_to=filters.date_to,
        )
    return rows, added_ids, int(blob.get("total_count") or 0)


def attach_product_items(db, look: Look, rows: list, added_ids: list[int]) -> None:
    """줄마다 품목 묶음을 붙인다. PC 표의 펼친 줄만 읽으므로 휴대폰에서는 부르지 않는다."""
    fingerprint = {
        **_who(look, version=3), "filters": _list_filters(look), "order_ids": sorted(order.id for order in rows),
    }
    blob = _cached(
        "measurement_product_items_build", TTL_PAYLOAD_ASSEMBLY, fingerprint,
        lambda: compute_measurement_product_items_build(db, rows, added_ids),
    )
    items_by_id = blob.get("product_items_by_id") or {}
    for order in rows:
        order.product_items = items_by_id.get(str(order.id), [])


def _who(look: Look, *, version: int) -> dict[str, Any]:
    return {"v": version, "partner_org": look.partner_org, "user": list_user_visibility_fingerprint(look.user)}


def _list_filters(look: Look) -> dict[str, Any]:
    filters = look.filters
    return {
        "q": filters.search_q,
        "mine": "1" if look.mine else "",
        "date_from": filters.date_from,
        "date_to": filters.date_to,
        "selected_date": filters.selected_date,
        "use_range": filters.use_range,
        "use_single_day": filters.use_single_day,
    }


def _cached(name: str, seconds: int, fingerprint: dict, compute: Callable[[], dict]) -> dict:
    key = build_dashboard_cache_key("measurement", name, fingerprint)
    return get_or_compute_dashboard_slice(key, seconds, compute, page="measurement", slice_name=name)
