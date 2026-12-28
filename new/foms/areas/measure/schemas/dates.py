"""주문 한 건에 적힌 실측 날짜를 모두 모은다."""

from __future__ import annotations

import datetime
from collections.abc import Iterator

from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.drawing_confirm_partial import active_items


def _append_unique_dates(target_dates, seen_dates, raw_value) -> None:
    if not raw_value:
        return
    for chunk in str(raw_value).split(','):
        normalized = _normalize_date_to_yyyymmdd(chunk.strip())
        if not normalized or normalized in seen_dates:
            continue
        seen_dates.add(normalized)
        target_dates.append(normalized)


def _has_date(erp_date) -> bool:
    """주문 문서의 실측 칸에 읽을 수 있는 날짜가 하나라도 있는가."""
    if not isinstance(erp_date, dict):
        return False
    return any(_normalize_date_to_yyyymmdd(chunk.strip()) for chunk in str(erp_date.get('date') or '').split(','))


def extract_all_measurement_dates(order):
    """주문의 대표 실측일과 품목별 실측일을 겹치지 않게 모두 모은다.

    - 일정표(schedule_dates)에 적힌 날짜부터 읽는다.
    - ERP 주문의 실측 칸에 날짜가 있으면 그 날짜를 믿는다. 이때 옛 실측일 컬럼과
      거기서 일정표로 옮겨 온 날짜는 보지 않는다.
    - 일정표에 빠진 날짜가 있을 수 있어 ERP 주문은 주문 문서의 날짜도 합친다.
    """
    dates = []
    seen_dates = set()
    is_erp_order = is_erp_order_record(order)
    sd = order.structured_data if isinstance(getattr(order, 'structured_data', None), dict) else {}
    erp_date = (sd.get('schedule') or {}).get('measurement') or {}
    trust_erp_date = is_erp_order and _has_date(erp_date)

    for scheduled in getattr(order, 'schedule_dates', None) or ():
        if trust_erp_date and getattr(scheduled, 'source', None) == 'legacy_column':
            continue
        if scheduled.kind == 'measurement' and scheduled.date:
            _append_unique_dates(dates, seen_dates, scheduled.date)

    if not trust_erp_date:
        _append_unique_dates(dates, seen_dates, getattr(order, 'measurement_date', None))

    if is_erp_order and sd:
        if isinstance(erp_date, dict):
            _append_unique_dates(dates, seen_dates, erp_date.get('date'))
        for it in active_items(sd):  # 취소 품목 날짜는 일정에 남기지 않는다
            _append_unique_dates(dates, seen_dates, it.get('measurement_date'))

    return dates


def days_between(start: datetime.date, end: datetime.date) -> list[datetime.date]:
    """``start`` 부터 ``end`` 까지 하루하루(두 끝 포함)."""
    return [start + datetime.timedelta(days=offset) for offset in range((end - start).days + 1)]


def dates_in_window(order, start: datetime.date, end: datetime.date) -> Iterator[str]:
    """주문의 실측 날짜 가운데 ``start`` 부터 ``end`` 까지의 것만 준다. 달력에 없는 날은 건너뛴다."""
    for value in extract_all_measurement_dates(order):
        try:
            day = datetime.datetime.strptime(value, '%Y-%m-%d').date()
        except ValueError:
            continue
        if start <= day <= end:
            yield day.strftime('%Y-%m-%d')
