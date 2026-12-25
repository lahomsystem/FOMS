"""실측 현황 주소에 붙은 거르는 값(날짜 · 기간 · 담당 · 찾는 말)을 읽는다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from datetime import date

from foms.services.request_utils import get_search_query_arg

# 기간 조회 최대 창(일). 3개월(92일)을 초과하는 range는 date_to를 date_from+92일로 clamp.
MEASUREMENT_RANGE_MAX_DAYS = 92


@dataclass(frozen=True)
class MeasurementDashboardFilters:
    """실측 대시보드 라우트가 사용하는 파싱·정규화된 필터 값 묶음."""

    search_q: str
    date_from: str
    date_to: str
    open_map: bool
    use_range: bool
    use_single_day: bool
    selected_date: str
    range_start: date
    range_end: date
    range_start_str: str
    range_end_str: str
    manager_filter: str


def _is_day(text: str) -> bool:
    try:
        datetime.datetime.strptime(text, '%Y-%m-%d')
    except ValueError:
        return False
    return True


def _check_range(date_from: str, date_to: str) -> tuple[bool, str]:
    """기간으로 볼 수 있는지와 끝 날짜. 석 달을 넘으면 끝 날짜를 당긴다."""
    if not (_is_day(date_from) and _is_day(date_to)):
        return False, date_to
    first = datetime.datetime.strptime(date_from, '%Y-%m-%d').date()
    last = first + datetime.timedelta(days=MEASUREMENT_RANGE_MAX_DAYS)
    if datetime.datetime.strptime(date_to, '%Y-%m-%d').date() > last:
        return True, last.strftime('%Y-%m-%d')
    return True, date_to


def parse_measurement_dashboard_filters(request, today_kst) -> MeasurementDashboardFilters:
    """`erp_measurement_dashboard`의 request.args 파싱·정규화를 동작 보존으로 분리.

    Args:
        request: Flask 요청 객체.
        today_kst: get_today_kst() 결과(라우트와 동일 인스턴스). 기본 날짜·패널 창 기준.

    Returns:
        MeasurementDashboardFilters: 라우트가 그대로 쓰는 정규화 필터 값.
    """
    today_date = today_kst.strftime('%Y-%m-%d')
    search_q = get_search_query_arg('q', 'search', 'manager')
    date_from = (request.args.get('date_from') or '').strip()
    date_to = (request.args.get('date_to') or '').strip()
    req_date = (request.args.get('date') or '').strip()
    open_map = request.args.get('open_map') == '1'
    manager_filter = (request.args.get('manager_filter') or '').strip()

    use_range = bool(date_from and date_to)
    if use_range:
        use_range, date_to = _check_range(date_from, date_to)
    use_single_day = bool(req_date) and not use_range and _is_day(req_date)
    # 기본 진입은 당일 주문만 로드한다. 전체 목록 로드는 대시보드 기본 동작에서 제외.
    if not use_range and not use_single_day:
        req_date = today_date
        use_single_day = True
    selected_date = req_date

    range_start = today_kst
    range_end = today_kst + datetime.timedelta(days=14)
    range_start_str = range_start.strftime('%Y-%m-%d')
    range_end_str = range_end.strftime('%Y-%m-%d')

    return MeasurementDashboardFilters(
        search_q=search_q,
        date_from=date_from,
        date_to=date_to,
        open_map=open_map,
        use_range=use_range,
        use_single_day=use_single_day,
        selected_date=selected_date,
        range_start=range_start,
        range_end=range_end,
        range_start_str=range_start_str,
        range_end_str=range_end_str,
        manager_filter=manager_filter,
    )
