"""오늘부터 두 주 동안 날짜마다 어디로 실측을 가는지 모은다."""

from __future__ import annotations

import datetime
import logging
from typing import Any

from foms.areas.measure.queries.board import orders_on_days
from foms.areas.measure.schemas.dates import dates_in_window, days_between
from foms.areas.measure.schemas.region import annotate_measurement_case_groups, measurement_case_sort_key
from foms.areas.measure.service.panel import holidays_between
from foms.services.erp_display import self_measurement_four_checks_done
from foms.services.erp_permissions import is_order_related_to_user

logger = logging.getLogger(__name__)

#: 한 번에 읽는 주문의 상한. 두 주 안의 주문은 많아야 수백 건이라 닿으면 무언가 잘못된 것이다.
MEASUREMENT_PANEL_SAFETY_CAP = 2000
#: 오늘 뒤로 며칠까지 보여 줄지.
DAYS_AHEAD = 14
DAY_LABELS = ('월', '화', '수', '목', '금', '토', '일')


def upcoming_days(db, today: datetime.date, user: Any, mine: Any) -> list[dict[str, Any]]:
    """날짜마다의 건수와 갈 곳."""
    last_day = today + datetime.timedelta(days=DAYS_AHEAD)
    days = days_between(today, last_day)
    window = [day.strftime('%Y-%m-%d') for day in days]
    orders = orders_on_days(db, window, MEASUREMENT_PANEL_SAFETY_CAP)
    if len(orders) >= MEASUREMENT_PANEL_SAFETY_CAP:
        logger.warning(
            "measurement summary panel safety cap fired: cap=%s window=%s~%s",
            MEASUREMENT_PANEL_SAFETY_CAP, window[0], window[-1],
        )
    if mine:
        orders = [order for order in orders if is_order_related_to_user(order, user)]

    cases: dict[str, list[dict]] = {date_str: [] for date_str in window}
    for order in orders:
        if self_measurement_four_checks_done(order):
            continue
        case = _case(order)
        for date_str in dates_in_window(order, today, last_day):
            cases[date_str].append(dict(case))

    holidays = holidays_between(today, last_day)
    return [_day(day, cases[date_str], date_str in holidays, day == today) for day, date_str in zip(days, window, strict=True)]


def _day(day: datetime.date, cases: list[dict], is_holiday: bool, is_today: bool) -> dict[str, Any]:
    # 수도권 먼저, 그 안에서 지역끼리 묶고 방문 시각이 이른 차례로 세운다.
    annotate_measurement_case_groups(cases)
    cases.sort(key=measurement_case_sort_key)
    regional = sum(1 for case in cases if case['is_regional'])
    return {
        'date': day.strftime('%Y-%m-%d'),
        'day_label': DAY_LABELS[day.weekday()],
        'count': len(cases),
        'count_regional': regional,
        'count_metro': len(cases) - regional,
        'cases': cases,
        'is_weekend': day.weekday() >= 5,
        'is_holiday': is_holiday,
        'is_today': is_today,
    }


def _case(order) -> dict[str, Any]:
    """갈 곳 한 줄. 새 주문서로 받은 주문은 주문서에 적힌 값을 먼저 쓴다."""
    sheet = order.structured_data if order.is_erp_order and order.structured_data else {}
    customer = (sheet.get('parties') or {}).get('customer') or {}
    schedule = (sheet.get('schedule') or {}).get('measurement') or {}
    return {
        'id': order.id,
        'customer_name': customer.get('name') or order.customer_name or '이름없음',
        'address': _sheet_address(sheet.get('site') or {}) or order.address or '-',
        'time': schedule.get('time') or order.measurement_time or '',
        'is_regional': order.is_regional is True,
    }


def _sheet_address(site: dict) -> str:
    """주문서의 온 주소. 없으면 주소와 상세 주소를 잇는다. '-' 는 빈 칸으로 본다."""
    full = site.get('address_full')
    if full and full.strip() and full != '-':
        return full.strip()
    # 온 주소를 쓸 수 있으면 아래 두 칸은 보지 않는다. 거기에 글자가 아닌 값이 있어도 화면이 멈추지 않는다.
    main = (site.get('address_main') or '').strip()
    detail = site.get('address_detail') if main else ''
    if detail and detail.strip() and detail != '-':
        return f"{main} {detail.strip()}"
    return main
