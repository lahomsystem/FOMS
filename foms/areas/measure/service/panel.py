"""날짜 칸마다 실측 건수와 품목 묶음을 셈한다."""

from __future__ import annotations

import datetime

from sqlalchemy.orm import load_only

from foms.areas.measure.queries.board import PANEL_COLUMNS, panel_orders
from foms.areas.measure.queries.scope import orders_missing_from_schedule
from foms.areas.measure.schemas.dates import dates_in_window, days_between, extract_all_measurement_dates
from foms.services.common.business_calendar import get_holidays_kr
from foms.services.erp_display import self_measurement_four_checks_done
from foms.services.erp_product_items import build_product_items_for_orders


def _order_is_regional_for_panel(order) -> bool:
    """패널 건수 분류용 지방주문 여부."""
    return getattr(order, 'is_regional', False) is True


def _accumulate_measurement_panel_date_counts(
    measurement_counts: dict,
    regional_counts: dict,
    metro_counts: dict,
    order,
    date_key: str,
) -> None:
    """날짜별 전체·지방·수도권 건수를 누적한다."""
    measurement_counts[date_key] = measurement_counts.get(date_key, 0) + 1
    if _order_is_regional_for_panel(order):
        regional_counts[date_key] = regional_counts.get(date_key, 0) + 1
    else:
        metro_counts[date_key] = metro_counts.get(date_key, 0) + 1


def panel_date_count_fields(
    measurement_counts: dict,
    regional_counts: dict,
    metro_counts: dict,
    date_str: str,
) -> dict:
    """패널 row/API 공통 count 필드."""
    total = measurement_counts.get(date_str, 0)
    regional = regional_counts.get(date_str, 0)
    metro = metro_counts.get(date_str, 0)
    return {
        'count': total,
        'count_regional': regional,
        'count_metro': metro,
    }


def compute_measurement_panel_assembly(
    base_query,
    current_user,
    mine_filter_active,
    selected_date,
    range_start,
    range_end,
    range_start_str,
    range_end_str,
):
    """날짜 칸마다의 건수와, 그 셈에 든 주문 번호.

    Returns:
        {"panel_summary_stat_cards": [...], "panel_row_ids": [...],
         "panel_fallback_supplement_ids": [일정표에 없어 따로 찾아 더한 주문]}
    """
    orders = panel_orders(base_query, current_user, mine_filter_active, range_start_str, range_end_str)
    known_ids = {order.id for order in orders}
    supplement_ids: list[int] = []
    days = [day.strftime('%Y-%m-%d') for day in days_between(range_start, range_end)]
    for order in orders_missing_from_schedule(
        base_query, days, current_user, mine_filter_active, load_only(*PANEL_COLUMNS)
    ):
        if order.id in known_ids:
            continue
        if not any(range_start_str <= day <= range_end_str for day in extract_all_measurement_dates(order)):
            continue
        orders.append(order)
        known_ids.add(order.id)
        supplement_ids.append(order.id)

    return {
        "panel_summary_stat_cards": _date_cards(orders, selected_date, range_start, range_end),
        "panel_row_ids": sorted(known_ids),
        "panel_fallback_supplement_ids": sorted(supplement_ids),
    }


def holidays_between(start: datetime.date, end: datetime.date) -> set:
    """두 날짜가 든 해의 공휴일('YYYY-MM-DD')."""
    holidays: set = set()
    for year in {start.year, end.year}:
        holidays |= get_holidays_kr(year)
    return holidays


def _date_cards(orders: list, selected_date: str, start: datetime.date, end: datetime.date) -> list[dict]:
    totals: dict = {}
    regional: dict = {}
    metro: dict = {}
    for order in orders:
        if self_measurement_four_checks_done(order):
            continue
        for day in dates_in_window(order, start, end):
            _accumulate_measurement_panel_date_counts(totals, regional, metro, order, day)

    holidays = holidays_between(start, end)
    cards = []
    for day in days_between(start, end):
        date_str = day.strftime('%Y-%m-%d')
        cards.append({
            'date': date_str,
            **panel_date_count_fields(totals, regional, metro, date_str),
            'weekday': day.weekday(),
            'is_weekend': day.weekday() >= 5,
            'is_holiday': date_str in holidays,
            'is_selected': date_str == selected_date,
        })
    return cards


def compute_measurement_product_items_build(db, rows, row_fallback_added_ids):
    """줄마다 품목 묶음을 만든다. ``rows`` 의 ``product_items`` 도 함께 채운다.

    Returns:
        {"product_items_by_id": {주문 번호 글자: 품목들}, "main_table_fallback_row_ids": [...]}
    """
    build_product_items_for_orders(db, rows)
    return {
        "product_items_by_id": {
            str(o.id): (getattr(o, "product_items", None) or []) for o in rows
        },
        "main_table_fallback_row_ids": sorted(row_fallback_added_ids),
    }
