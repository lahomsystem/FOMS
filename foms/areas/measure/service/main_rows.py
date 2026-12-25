"""실측 현황 표의 줄을 만든다."""

from __future__ import annotations

import datetime
import logging

from sqlalchemy.orm import selectinload

from foms.areas.measure.queries.board import linked_order
from foms.areas.measure.queries.scope import (
    MEASUREMENT_MAIN_DISPLAY_CAP,
    fetch_measurement_main_seed_rows,
    orders_missing_from_schedule,
)
from foms.areas.measure.schemas.dates import days_between, extract_all_measurement_dates
from foms.services.erp_display import (
    _ensure_dict,
    apply_erp_display_fields_to_orders,
    self_measurement_four_checks_done,
)
from foms.services.erp_permissions import is_order_related_to_user
from models import Order

logger = logging.getLogger(__name__)

#: 기간을 볼 때 하루하루 맞춰 보는 날수의 상한(석 달).
MAX_DAYS = 93


def compute_measurement_main_rows_blob(
    db,
    base_query,
    list_query,
    current_user,
    mine_filter_active,
    selected_date,
    use_range,
    use_single_day,
    date_from,
    date_to,
    focus_order_id,
    partner_org: str = '',
) -> dict:
    """JSON DTO for measurement main_rows micro-cache.

    ``total_count`` 는 표시 상한(:data:`MEASUREMENT_MAIN_DISPLAY_CAP`) 적용 **전** 모집단이다.
    3개월 범위 조회처럼 모집단이 상한을 넘으면 화면이 조용히 잘리므로(운영 실측: 92일
    조회 1069건 중 300건), 잘렸다는 사실을 화면과 로그에 남기기 위해 함께 캐시한다.
    """
    total_count = int(list_query.order_by(None).count() or 0)
    if total_count > MEASUREMENT_MAIN_DISPLAY_CAP:
        logger.warning(
            "[measurement] 메인 목록 표시 상한 발동: 모집단 %s건 > 상한 %s건",
            total_count, MEASUREMENT_MAIN_DISPLAY_CAP,
        )
    seed_rows = fetch_measurement_main_seed_rows(list_query)
    rows, row_fallback_added_ids = build_measurement_main_rows(
        db,
        base_query,
        seed_rows,
        current_user,
        mine_filter_active,
        selected_date,
        use_range,
        use_single_day,
        date_from,
        date_to,
        focus_order_id,
        partner_org,
    )
    return {
        "order_ids": [int(o.id) for o in rows],
        "row_fallback_added_ids": [int(x) for x in row_fallback_added_ids],
        "total_count": total_count,
    }


def hydrate_measurement_main_rows(
    base_query,
    blob: dict,
    *,
    selected_date: str,
    use_range: bool,
    use_single_day: bool,
    date_from: str,
    date_to: str,
) -> tuple[list, list[int]]:
    """Rehydrate cached main rows via base_query (not date-joined list_query).

    Blob order_ids are authoritative on cache hit — focus_order deep-links may sit
    outside the selected date window and must not be dropped by schedule join filters.
    """
    order_ids = [int(x) for x in (blob.get("order_ids") or [])]
    row_fallback_added_ids = [int(x) for x in (blob.get("row_fallback_added_ids") or [])]
    if not order_ids:
        return [], row_fallback_added_ids
    fetched = (
        base_query.order_by(None)
        .filter(Order.id.in_(order_ids))
        .options(selectinload(Order.schedule_dates))
        .all()
    )
    by_id = {int(o.id): o for o in fetched}
    rows = []
    for oid in order_ids:
        order = by_id.get(oid)
        if order is None:
            continue
        order.structured_data = _ensure_dict(order.structured_data)  # type: ignore[assignment]
        rows.append(order)
    hydrated_ids = {int(o.id) for o in rows}
    row_fallback_added_ids = [x for x in row_fallback_added_ids if x in hydrated_ids]
    _show_dates(rows, selected_date if use_single_day else '', date_from if use_range else '', date_to if use_range else '')
    return rows, row_fallback_added_ids


def _show_dates(rows: list, selected_date: str, date_from: str, date_to: str) -> None:
    """줄마다 화면에 적을 칸을 채운다. 고른 날짜를 앞에 둔다."""
    for row in rows:
        row.measurement_dates_display = _build_measurement_dates_for_display(
            row, selected_date=selected_date, date_from=date_from, date_to=date_to
        )
    apply_erp_display_fields_to_orders(rows)


def _order_matches_measurement_window(order, selected_date='', date_from='', date_to=''):
    all_dates = extract_all_measurement_dates(order)
    if selected_date:
        return selected_date in all_dates
    if date_from and date_to:
        return any(date_from <= d <= date_to for d in all_dates)
    return bool(all_dates)


def _build_measurement_dates_for_display(order, selected_date='', date_from='', date_to=''):
    all_dates = extract_all_measurement_dates(order)
    if selected_date and selected_date in all_dates:
        return [selected_date] + [d for d in all_dates if d != selected_date]
    if date_from and date_to:
        matched = [d for d in all_dates if date_from <= d <= date_to]
        others = [d for d in all_dates if d not in matched]
        return matched + others
    return all_dates


def build_measurement_main_rows(
    db,
    base_query,
    all_rows,
    current_user,
    mine_filter_active,
    selected_date,
    use_range,
    use_single_day,
    date_from,
    date_to,
    focus_order_id,
    partner_org: str = '',
):
    """표에 올릴 주문을 고르고, 일정표에 빠진 주문과 주소에 적힌 주문을 더한다.

    Returns:
        (줄, 일정표에 없어 따로 찾아 더한 주문 번호)
    """
    single_day = selected_date if use_single_day else ''
    first_day, last_day = (date_from, date_to) if use_range and date_from and date_to else ('', '')
    rows = [
        order for order in all_rows
        if not self_measurement_four_checks_done(order)
        and _fits_chosen_days(order, single_day, first_day, last_day)
    ]

    row_fallback_added_ids: list[int] = []
    existing_row_ids = {o.id for o in rows}
    days = [single_day] if single_day else _days_between(first_day, last_day)
    for order in orders_missing_from_schedule(base_query, days, current_user, mine_filter_active):
        if order.id in existing_row_ids or self_measurement_four_checks_done(order):
            continue
        if not _order_matches_measurement_window(order, selected_date=selected_date, date_from=date_from, date_to=date_to):
            continue
        rows.append(order)
        existing_row_ids.add(order.id)
        row_fallback_added_ids.append(order.id)

    if focus_order_id and focus_order_id not in existing_row_ids:
        focus_row = _linked_row(db, focus_order_id, partner_org, current_user, mine_filter_active)
        if focus_row is not None:
            # 상한으로 자르기 전에 맨 앞에 넣어, 목록이 가득 차도 빠지지 않게 한다.
            rows.insert(0, focus_row)

    rows = rows[:MEASUREMENT_MAIN_DISPLAY_CAP]
    _show_dates(rows, single_day, date_from if use_range else '', date_to if use_range else '')
    return rows, row_fallback_added_ids


def _fits_chosen_days(order, single_day: str, first_day: str, last_day: str) -> bool:
    """고른 날이 없으면 모두 맞는 것으로 본다."""
    if not single_day and not first_day:
        return True
    return _order_matches_measurement_window(order, selected_date=single_day, date_from=first_day, date_to=last_day)


def _days_between(first_day: str, last_day: str) -> list[str]:
    """기간의 하루하루. 석 달까지만."""
    if not first_day:
        return []
    start = datetime.datetime.strptime(first_day, '%Y-%m-%d').date()
    end = datetime.datetime.strptime(last_day, '%Y-%m-%d').date()
    return [day.strftime('%Y-%m-%d') for day in days_between(start, end)[:MAX_DAYS]]


def _linked_row(db, order_id: int, partner_org: str, current_user, mine_filter_active):
    """주소에 적힌 주문(``?focus_order=``). 날짜는 따지지 않지만, '내 것만'이면 남의 주문은 넣지 않는다."""
    order = linked_order(db, order_id, partner_org)
    if order is None or (mine_filter_active and not is_order_related_to_user(order, current_user)):
        return None
    order.structured_data = _ensure_dict(order.structured_data)  # type: ignore[assignment]
    return order
